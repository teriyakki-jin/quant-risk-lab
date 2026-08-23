import pandas as pd
from gs_quant.timeseries import max_drawdown, returns, volatility


def simple_returns(prices: pd.Series) -> pd.Series:
    """Calculate simple returns with GS Quant and drop its leading null."""
    return returns(prices).dropna()


def rolling_realized_volatility(prices: pd.Series, window: int) -> pd.Series:
    """Return annualized volatility as a decimal; GS Quant emits percentage points."""
    result = volatility(prices, window, annualization_factor=252)
    return (result / 100.0).dropna()


def running_max_drawdown(prices: pd.Series) -> pd.Series:
    return max_drawdown(prices).dropna()
