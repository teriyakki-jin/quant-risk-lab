import hashlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.analytics.portfolio import TRADING_DAYS, PortfolioAnalysis

CALCULATION_VERSION = "qrl-analytics-0.2.0"
AUDIT_TOLERANCE = 1e-10


@dataclass(frozen=True)
class AuditCheck:
    status: str
    difference: float
    message: str


@dataclass(frozen=True)
class ConcentrationAudit:
    hhi: float
    effective_assets: float
    level: str


@dataclass(frozen=True)
class RiskAudit:
    overall_status: str
    reproducibility_id: str
    snapshot_hash: str
    calculation_version: str
    checks: dict[str, AuditCheck]
    concentration: ConcentrationAudit
    largest_risk_driver: str


def create_snapshot_hash(prices: pd.DataFrame) -> str:
    canonical = prices.sort_index().reindex(sorted(prices.columns), axis=1)
    lines = [",".join(["date", *canonical.columns])]
    for index, row in canonical.iterrows():
        values = [format(float(value), ".17g") for value in row]
        lines.append(",".join([pd.Timestamp(index).isoformat(), *values]))
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _status(condition: bool) -> str:
    return "PASS" if condition else "FAIL"


def _concentration(weights: pd.Series) -> ConcentrationAudit:
    hhi = float(np.square(weights.astype(float)).sum())
    level = "HIGH" if hhi >= 0.35 else "MODERATE" if hhi >= 0.20 else "LOW"
    return ConcentrationAudit(hhi=hhi, effective_assets=1.0 / hhi, level=level)


def _calculation_difference(
    prices: pd.DataFrame,
    weights: pd.Series,
    analysis: PortfolioAnalysis,
    var_confidence: float,
) -> float:
    aligned_weights = weights.reindex(prices.columns)
    portfolio_returns = prices.pct_change().dropna().dot(aligned_weights)
    cumulative_return = float((1.0 + portfolio_returns).prod() - 1.0)
    annual_volatility = float(portfolio_returns.std(ddof=1) * np.sqrt(TRADING_DAYS))
    wealth = pd.concat(
        [
            pd.Series([1.0], index=[prices.index[0]]),
            (1.0 + portfolio_returns).cumprod(),
        ]
    )
    maximum_drawdown = float((wealth / wealth.cummax() - 1.0).min())
    historical_var = float(portfolio_returns.quantile(1.0 - var_confidence))
    return max(
        abs(cumulative_return - analysis.cumulative_return),
        abs(annual_volatility - analysis.annual_volatility),
        abs(maximum_drawdown - analysis.maximum_drawdown),
        abs(historical_var - analysis.historical_var),
    )


def build_risk_audit(
    prices: pd.DataFrame,
    weights: pd.Series,
    analysis: PortfolioAnalysis,
    rolling_window: int = 20,
    var_confidence: float = 0.95,
) -> RiskAudit:
    snapshot_hash = create_snapshot_hash(prices)
    canonical_weights = ",".join(
        f"{symbol}:{format(float(weight), '.12g')}"
        for symbol, weight in weights.sort_index().items()
    )
    identity = hashlib.sha256(
        (
            f"{CALCULATION_VERSION}|{snapshot_hash}|{canonical_weights}"
            f"|rollingWindow:{rolling_window}|varConfidence:{var_confidence:.12g}"
        ).encode()
    ).hexdigest()

    missing_count = int(prices.isna().sum().sum())
    data_is_valid = (
        len(prices) >= 60
        and missing_count == 0
        and prices.index.is_monotonic_increasing
        and prices.index.is_unique
    )
    weight_difference = abs(float(weights.sum()) - 1.0)
    weights_are_valid = bool((weights > 0).all() and weight_difference <= 1e-6)
    calculation_difference = _calculation_difference(prices, weights, analysis, var_confidence)
    reconciliation_difference = abs(
        sum(item.volatility_contribution for item in analysis.risk) - analysis.annual_volatility
    )
    checks = {
        "dataQuality": AuditCheck(
            _status(data_is_valid),
            float(missing_count),
            f"{len(prices)} observations; {missing_count} missing values",
        ),
        "weightValidation": AuditCheck(
            _status(weights_are_valid),
            weight_difference,
            f"Weight total: {weights.sum():.12g}",
        ),
        "calculationValidation": AuditCheck(
            _status(calculation_difference <= AUDIT_TOLERANCE),
            calculation_difference,
            "Independent NumPy/Pandas cross-check",
        ),
        "riskReconciliation": AuditCheck(
            _status(reconciliation_difference <= AUDIT_TOLERANCE),
            reconciliation_difference,
            "Component risk sum versus portfolio volatility",
        ),
    }
    largest_risk_driver = max(analysis.risk, key=lambda item: item.volatility_contribution).symbol
    return RiskAudit(
        overall_status=_status(all(check.status == "PASS" for check in checks.values())),
        reproducibility_id=f"qrl_{identity[:16]}",
        snapshot_hash=snapshot_hash,
        calculation_version=CALCULATION_VERSION,
        checks=checks,
        concentration=_concentration(weights),
        largest_risk_driver=largest_risk_driver,
    )
