import math

import numpy as np
import pandas as pd
import pytest

from app.analytics.portfolio import analyze_portfolio
from app.analytics.scenario import apply_price_shocks


def _prices() -> pd.DataFrame:
    index = pd.date_range("2024-01-02", periods=8, freq="B")
    return pd.DataFrame(
        {
            "AAA": [100, 102, 101, 104, 106, 103, 107, 109],
            "BBB": [100, 99, 101, 100, 98, 101, 100, 102],
        },
        index=index,
        dtype=float,
    )


def test_analysis_matches_independent_reference_calculation():
    prices = _prices()
    weights = pd.Series({"AAA": 0.6, "BBB": 0.4})
    asset_returns = prices.pct_change().dropna()
    expected_returns = asset_returns.dot(weights)

    result = analyze_portfolio(prices, weights, rolling_window=3, var_confidence=0.95)

    assert result.cumulative_return == pytest.approx(float((1 + expected_returns).prod() - 1))
    assert result.annual_volatility == pytest.approx(
        float(expected_returns.std(ddof=1) * math.sqrt(252))
    )
    assert result.historical_var == pytest.approx(float(expected_returns.quantile(0.05)))
    assert result.maximum_drawdown <= 0
    assert result.asset_returns.equals(asset_returns)


def test_risk_contributions_reconcile_to_portfolio_volatility():
    result = analyze_portfolio(_prices(), pd.Series({"AAA": 0.6, "BBB": 0.4}), rolling_window=3)

    total_component_risk = sum(item.volatility_contribution for item in result.risk)
    total_percent = sum(item.contribution_percent for item in result.risk)

    assert total_component_risk == pytest.approx(result.annual_volatility)
    assert total_percent == pytest.approx(1.0)


def test_gs_quant_rolling_volatility_is_exposed_as_decimal_not_percent():
    result = analyze_portfolio(_prices(), pd.Series({"AAA": 0.6, "BBB": 0.4}), rolling_window=3)
    expected = result.portfolio_returns.rolling(3).std(ddof=1) * np.sqrt(252)

    pd.testing.assert_series_equal(result.rolling_volatility, expected.dropna(), check_freq=False)


def test_analysis_rejects_missing_or_misaligned_data():
    prices = _prices()
    prices.loc[prices.index[2], "AAA"] = np.nan

    with pytest.raises(ValueError, match="missing"):
        analyze_portfolio(prices, pd.Series({"AAA": 0.6, "BBB": 0.4}))

    with pytest.raises(ValueError, match="match"):
        analyze_portfolio(_prices(), pd.Series({"AAA": 1.0}))


def test_zero_volatility_portfolio_returns_finite_zero_metrics():
    index = pd.date_range("2024-01-02", periods=8, freq="B")
    prices = pd.DataFrame({"CASHLIKE": [100.0] * 8}, index=index)

    result = analyze_portfolio(prices, pd.Series({"CASHLIKE": 1.0}), rolling_window=3)

    assert result.annual_volatility == 0
    assert result.sharpe_ratio == 0
    assert result.historical_var == 0
    assert result.risk[0].volatility_contribution == 0
    assert result.risk[0].contribution_percent == 0


def test_stress_scenario_attributes_loss_by_position():
    result = apply_price_shocks(
        pd.Series({"AAPL": 0.3, "MSFT": 0.25, "NVDA": 0.2, "SPY": 0.25}),
        {"AAPL": -0.1, "MSFT": -0.12, "NVDA": -0.2, "SPY": -0.08},
    )

    assert result.portfolio_return == pytest.approx(-0.12)
    assert result.contributions["NVDA"] == pytest.approx(-0.04)
    assert result.largest_loss_symbol == "NVDA"
    assert sum(result.post_shock_weights.values()) == pytest.approx(1.0)


def test_stress_scenario_requires_exact_symbols_and_safe_shock_range():
    weights = pd.Series({"AAPL": 0.5, "SPY": 0.5})

    with pytest.raises(ValueError, match="exactly match"):
        apply_price_shocks(weights, {"AAPL": -0.1})

    with pytest.raises(ValueError, match="between -1.0 and 1.0"):
        apply_price_shocks(weights, {"AAPL": -1.1, "SPY": 0.0})

    with pytest.raises(ValueError, match="entire portfolio value"):
        apply_price_shocks(weights, {"AAPL": -1.0, "SPY": -1.0})
