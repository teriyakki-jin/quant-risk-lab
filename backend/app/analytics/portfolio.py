from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.analytics.gs_quant_adapter import (
    rolling_realized_volatility,
    running_max_drawdown,
    simple_returns,
)

TRADING_DAYS = 252


@dataclass(frozen=True)
class RiskContribution:
    symbol: str
    volatility_contribution: float
    contribution_percent: float


@dataclass(frozen=True)
class PortfolioAnalysis:
    cumulative_return: float
    annual_volatility: float
    maximum_drawdown: float
    sharpe_ratio: float
    historical_var: float
    asset_returns: pd.DataFrame
    portfolio_returns: pd.Series
    cumulative_series: pd.Series
    rolling_volatility: pd.Series
    drawdown_series: pd.Series
    correlation: pd.DataFrame
    risk: tuple[RiskContribution, ...]


def _validate_inputs(prices: pd.DataFrame, weights: pd.Series) -> tuple[pd.DataFrame, pd.Series]:
    if prices.empty or len(prices) < 3:
        raise ValueError("prices must contain at least three observations")
    if prices.isna().any().any():
        raise ValueError("prices must not contain missing values")
    if set(prices.columns) != set(weights.index):
        raise ValueError("price symbols and weight symbols must match")
    if (prices <= 0).any().any():
        raise ValueError("prices must be positive")
    normalized_weights = weights.reindex(prices.columns).astype(float)
    if (normalized_weights <= 0).any() or not np.isclose(normalized_weights.sum(), 1.0):
        raise ValueError("weights must be positive and sum to 1.0")
    return prices.astype(float).sort_index(), normalized_weights


def analyze_portfolio(
    prices: pd.DataFrame,
    weights: pd.Series,
    rolling_window: int = 20,
    var_confidence: float = 0.95,
) -> PortfolioAnalysis:
    prices, weights = _validate_inputs(prices, weights)
    if not 2 <= rolling_window < len(prices):
        raise ValueError("rolling_window must be between 2 and the observation count")
    if not 0.5 < var_confidence < 1:
        raise ValueError("var_confidence must be between 0.5 and 1.0")

    asset_returns = pd.DataFrame(
        {column: simple_returns(prices[column]) for column in prices.columns}
    ).dropna()
    portfolio_returns = asset_returns.dot(weights)
    cumulative_series = (1.0 + portfolio_returns).cumprod() - 1.0
    portfolio_index = pd.concat(
        [
            pd.Series([1.0], index=[prices.index[0]], dtype=float),
            (1.0 + portfolio_returns).cumprod(),
        ]
    )
    rolling_volatility = rolling_realized_volatility(portfolio_index, rolling_window)
    drawdown_series = running_max_drawdown(portfolio_index)

    annual_volatility = float(portfolio_returns.std(ddof=1) * np.sqrt(TRADING_DAYS))
    annual_return = float(portfolio_returns.mean() * TRADING_DAYS)
    sharpe_ratio = annual_return / annual_volatility if annual_volatility else 0.0

    annual_covariance = asset_returns.cov() * TRADING_DAYS
    covariance_times_weights = annual_covariance.to_numpy() @ weights.to_numpy()
    if annual_volatility == 0:
        component_risk = np.zeros(len(weights))
        contribution_percent = np.zeros(len(weights))
    else:
        component_risk = weights.to_numpy() * covariance_times_weights / annual_volatility
        contribution_percent = component_risk / annual_volatility
    risk = tuple(
        RiskContribution(
            symbol=symbol,
            volatility_contribution=float(component),
            contribution_percent=float(percent),
        )
        for symbol, component, percent in zip(
            prices.columns, component_risk, contribution_percent, strict=True
        )
    )

    return PortfolioAnalysis(
        cumulative_return=float(cumulative_series.iloc[-1]),
        annual_volatility=annual_volatility,
        maximum_drawdown=float(drawdown_series.min()),
        sharpe_ratio=float(sharpe_ratio),
        historical_var=float(portfolio_returns.quantile(1.0 - var_confidence)),
        asset_returns=asset_returns,
        portfolio_returns=portfolio_returns,
        cumulative_series=cumulative_series,
        rolling_volatility=rolling_volatility,
        drawdown_series=drawdown_series,
        correlation=asset_returns.corr(),
        risk=risk,
    )
