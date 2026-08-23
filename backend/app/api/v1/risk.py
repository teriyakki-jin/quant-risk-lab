from datetime import datetime, timezone
from uuid import UUID

import pandas as pd
from fastapi import APIRouter, Request, status

from app.analytics.audit import RiskAudit, build_risk_audit
from app.analytics.portfolio import PortfolioAnalysis, analyze_portfolio
from app.analytics.scenario import apply_price_shocks
from app.api.dependencies import SessionDep
from app.api.v1.portfolios import _get_portfolio
from app.backtest.engine import BacktestResult, run_volatility_target_backtest
from app.core.errors import ApiError
from app.data.providers.base import MarketDataError
from app.db.models import AnalysisRun, BacktestRun, StressTestRun
from app.schemas.risk import AnalysisRequest, BacktestRequest, StressTestRequest

router = APIRouter(tags=["risk"])


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _series(series: pd.Series) -> list[dict[str, object]]:
    return [
        {"date": pd.Timestamp(index).date().isoformat(), "value": float(value)}
        for index, value in series.items()
    ]


def _load_prices(request: Request, symbols: list[str], start_date, end_date) -> pd.DataFrame:
    try:
        prices = request.app.state.market_data_provider.get_adjusted_close(
            symbols, start_date, end_date
        )
    except MarketDataError as error:
        raise ApiError(502, "market_data_unavailable", str(error)) from error
    if len(prices) < 60:
        raise ApiError(
            422,
            "insufficient_market_data",
            "At least 60 common trading observations are required",
            {"observationCount": len(prices)},
        )
    return prices.reindex(columns=symbols)


def _analysis_body(
    run_id: str,
    portfolio_id: str,
    source: str,
    prices: pd.DataFrame,
    result: PortfolioAnalysis,
    audit: RiskAudit,
) -> dict:
    return {
        "id": run_id,
        "portfolioId": portfolio_id,
        "calculatedAt": _timestamp(),
        "calculationVersion": audit.calculation_version,
        "reproducibilityId": audit.reproducibility_id,
        "data": {
            "source": source,
            "snapshotHash": audit.snapshot_hash,
            "actualStartDate": prices.index.min().date().isoformat(),
            "actualEndDate": prices.index.max().date().isoformat(),
            "observationCount": len(prices),
        },
        "metrics": {
            "cumulativeReturn": result.cumulative_return,
            "annualVolatility": result.annual_volatility,
            "maximumDrawdown": result.maximum_drawdown,
            "sharpeRatio": result.sharpe_ratio,
            "historicalVar95": result.historical_var,
        },
        "riskContributions": [
            {
                "symbol": item.symbol,
                "volatilityContribution": item.volatility_contribution,
                "contributionPercent": item.contribution_percent,
            }
            for item in result.risk
        ],
        "riskAudit": {
            "overallStatus": audit.overall_status,
            "checks": {
                name: {
                    "status": check.status,
                    "difference": check.difference,
                    "message": check.message,
                }
                for name, check in audit.checks.items()
            },
            "concentration": {
                "hhi": audit.concentration.hhi,
                "effectiveAssets": audit.concentration.effective_assets,
                "level": audit.concentration.level,
            },
            "largestRiskDriver": audit.largest_risk_driver,
        },
        "correlation": {
            row: {column: float(value) for column, value in values.items()}
            for row, values in result.correlation.to_dict(orient="index").items()
        },
        "series": {
            "cumulativeReturn": _series(result.cumulative_series),
            "rollingVolatility": _series(result.rolling_volatility),
            "drawdown": _series(result.drawdown_series),
        },
    }


@router.post("/portfolios/{portfolio_id}/analyses", status_code=status.HTTP_201_CREATED)
def create_analysis(
    portfolio_id: UUID,
    payload: AnalysisRequest,
    request: Request,
    session: SessionDep,
) -> dict:
    portfolio = _get_portfolio(session, portfolio_id)
    symbols = [position.symbol for position in portfolio.positions]
    weights = pd.Series({position.symbol: position.weight for position in portfolio.positions})
    prices = _load_prices(request, symbols, payload.start_date, payload.end_date)
    result = analyze_portfolio(prices, weights, payload.rolling_window, payload.var_confidence)
    audit = build_risk_audit(
        prices,
        weights,
        result,
        rolling_window=payload.rolling_window,
        var_confidence=payload.var_confidence,
    )
    run = AnalysisRun(
        portfolio_id=str(portfolio_id),
        parameters=payload.model_dump(mode="json", by_alias=True),
        result={},
    )
    session.add(run)
    session.flush()
    body = _analysis_body(
        run.id,
        str(portfolio_id),
        request.app.state.market_data_provider.source,
        prices,
        result,
        audit,
    )
    run.result = body
    session.commit()
    return body


@router.get("/analyses/{run_id}")
def get_analysis(run_id: UUID, session: SessionDep) -> dict:
    run = session.get(AnalysisRun, str(run_id))
    if run is None:
        raise ApiError(404, "analysis_not_found", "Analysis was not found")
    return run.result


@router.post("/portfolios/{portfolio_id}/stress-tests", status_code=status.HTTP_201_CREATED)
def create_stress_test(
    portfolio_id: UUID,
    payload: StressTestRequest,
    session: SessionDep,
) -> dict:
    portfolio = _get_portfolio(session, portfolio_id)
    weights = pd.Series({position.symbol: position.weight for position in portfolio.positions})
    try:
        result = apply_price_shocks(weights, payload.shocks)
    except ValueError as error:
        raise ApiError(422, "invalid_stress_scenario", str(error)) from error
    run = StressTestRun(
        portfolio_id=str(portfolio_id), parameters=payload.model_dump(mode="json"), result={}
    )
    session.add(run)
    session.flush()
    body = {
        "id": run.id,
        "portfolioId": str(portfolio_id),
        "name": payload.name,
        "calculatedAt": _timestamp(),
        "portfolioReturn": result.portfolio_return,
        "contributions": result.contributions,
        "postShockWeights": result.post_shock_weights,
        "largestLossSymbol": result.largest_loss_symbol,
    }
    run.result = body
    session.commit()
    return body


@router.get("/stress-tests/{run_id}")
def get_stress_test(run_id: UUID, session: SessionDep) -> dict:
    run = session.get(StressTestRun, str(run_id))
    if run is None:
        raise ApiError(404, "stress_test_not_found", "Stress test was not found")
    return run.result


def _backtest_body(run_id: str, portfolio_id: str, result: BacktestResult) -> dict:
    return {
        "id": run_id,
        "portfolioId": portfolio_id,
        "calculatedAt": _timestamp(),
        "metrics": {
            "strategyCumulativeReturn": result.cumulative_return,
            "baselineCumulativeReturn": result.baseline_cumulative_return,
            "annualVolatility": result.annual_volatility,
            "maximumDrawdown": result.maximum_drawdown,
            "turnover": result.turnover,
            "transactionCost": result.transaction_cost,
        },
        "series": {
            "strategyEquity": _series(result.strategy_equity),
            "baselineEquity": _series(result.baseline_equity),
            "riskScale": _series(result.risk_scale),
        },
    }


@router.post("/portfolios/{portfolio_id}/backtests", status_code=status.HTTP_201_CREATED)
def create_backtest(
    portfolio_id: UUID,
    payload: BacktestRequest,
    request: Request,
    session: SessionDep,
) -> dict:
    portfolio = _get_portfolio(session, portfolio_id)
    symbols = [position.symbol for position in portfolio.positions]
    weights = pd.Series({position.symbol: position.weight for position in portfolio.positions})
    prices = _load_prices(request, symbols, payload.start_date, payload.end_date)
    result = run_volatility_target_backtest(
        prices,
        weights,
        payload.lookback_days,
        payload.target_volatility,
        payload.rebalance_every_days,
        payload.transaction_cost_bps,
    )
    run = BacktestRun(
        portfolio_id=str(portfolio_id),
        parameters=payload.model_dump(mode="json", by_alias=True),
        result={},
    )
    session.add(run)
    session.flush()
    body = _backtest_body(run.id, str(portfolio_id), result)
    run.result = body
    session.commit()
    return body


@router.get("/backtests/{run_id}")
def get_backtest(run_id: UUID, session: SessionDep) -> dict:
    run = session.get(BacktestRun, str(run_id))
    if run is None:
        raise ApiError(404, "backtest_not_found", "Backtest was not found")
    return run.result
