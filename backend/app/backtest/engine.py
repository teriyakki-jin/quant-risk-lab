from dataclasses import dataclass

import numpy as np
import pandas as pd

TRADING_DAYS = 252


@dataclass(frozen=True)
class BacktestResult:
    cumulative_return: float
    baseline_cumulative_return: float
    annual_volatility: float
    maximum_drawdown: float
    transaction_cost: float
    turnover: float
    risk_scale: pd.Series
    strategy_returns: pd.Series
    strategy_equity: pd.Series
    baseline_equity: pd.Series


def _validate(prices: pd.DataFrame, weights: pd.Series, lookback_days: int) -> pd.Series:
    if prices.empty or prices.isna().any().any() or (prices <= 0).any().any():
        raise ValueError("prices must be complete and positive")
    if set(prices.columns) != set(weights.index):
        raise ValueError("price symbols and weight symbols must match")
    if not 2 <= lookback_days < len(prices) - 1:
        raise ValueError("lookback_days is outside the available history")
    normalized = weights.reindex(prices.columns).astype(float)
    if (normalized < 0).any() or not np.isclose(normalized.sum(), 1.0):
        raise ValueError("weights must be non-negative and sum to 1.0")
    return normalized


def _maximum_drawdown(equity: pd.Series) -> float:
    return float((equity / equity.cummax() - 1.0).min())


def run_volatility_target_backtest(
    prices: pd.DataFrame,
    weights: pd.Series,
    lookback_days: int = 20,
    target_volatility: float = 0.15,
    rebalance_every_days: int = 5,
    transaction_cost_bps: float = 5,
) -> BacktestResult:
    weights = _validate(prices, weights, lookback_days)
    if target_volatility <= 0 or rebalance_every_days < 1 or transaction_cost_bps < 0:
        raise ValueError("strategy parameters must be positive")

    asset_returns = prices.pct_change().dropna()
    portfolio_returns = asset_returns.dot(weights)
    realized_volatility = portfolio_returns.rolling(lookback_days).std(ddof=1) * np.sqrt(
        TRADING_DAYS
    )
    candidate_scale = (target_volatility / realized_volatility.shift(1)).clip(upper=1.0)
    candidate_scale = candidate_scale.replace([np.inf, -np.inf], 1.0).fillna(1.0)

    applied_scale = pd.Series(index=portfolio_returns.index, dtype=float)
    current_scale = 1.0
    for index, (date, candidate) in enumerate(candidate_scale.items()):
        if index % rebalance_every_days == 0:
            current_scale = float(candidate)
        applied_scale.loc[date] = current_scale

    scale_turnover = applied_scale.diff().abs().fillna(abs(applied_scale.iloc[0] - 1.0))
    daily_cost = scale_turnover * (transaction_cost_bps / 10_000.0)
    strategy_returns = portfolio_returns * applied_scale - daily_cost
    strategy_equity = (1.0 + strategy_returns).cumprod()

    baseline_equity = (prices / prices.iloc[0]).dot(weights)
    baseline_equity.name = "buy_and_hold"

    return BacktestResult(
        cumulative_return=float(strategy_equity.iloc[-1] - 1.0),
        baseline_cumulative_return=float(baseline_equity.iloc[-1] - 1.0),
        annual_volatility=float(strategy_returns.std(ddof=1) * np.sqrt(TRADING_DAYS)),
        maximum_drawdown=_maximum_drawdown(strategy_equity),
        transaction_cost=float(daily_cost.sum()),
        turnover=float(scale_turnover.sum()),
        risk_scale=applied_scale,
        strategy_returns=strategy_returns,
        strategy_equity=strategy_equity,
        baseline_equity=baseline_equity,
    )
