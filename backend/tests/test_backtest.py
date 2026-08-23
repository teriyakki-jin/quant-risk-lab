import pandas as pd
import pytest

from app.backtest.engine import run_volatility_target_backtest


def test_volatility_signal_is_applied_one_day_later():
    index = pd.date_range("2024-01-02", periods=9, freq="B")
    prices = pd.DataFrame(
        {"RISK": [100, 101, 102, 103, 80, 81, 79, 80, 82]},
        index=index,
        dtype=float,
    )

    result = run_volatility_target_backtest(
        prices,
        pd.Series({"RISK": 1.0}),
        lookback_days=3,
        target_volatility=0.10,
        rebalance_every_days=1,
        transaction_cost_bps=0,
    )

    shock_date = index[4]
    next_date = index[5]
    assert result.risk_scale.loc[shock_date] == pytest.approx(1.0)
    assert result.risk_scale.loc[next_date] < 1.0


def test_transaction_cost_reduces_strategy_result():
    index = pd.date_range("2024-01-02", periods=10, freq="B")
    prices = pd.DataFrame(
        {"RISK": [100, 102, 98, 103, 97, 104, 96, 105, 95, 106]},
        index=index,
        dtype=float,
    )
    weights = pd.Series({"RISK": 1.0})

    without_cost = run_volatility_target_backtest(
        prices, weights, 3, 0.10, 1, transaction_cost_bps=0
    )
    with_cost = run_volatility_target_backtest(prices, weights, 3, 0.10, 1, transaction_cost_bps=10)

    assert with_cost.cumulative_return < without_cost.cumulative_return
    assert with_cost.transaction_cost > 0


def test_buy_and_hold_baseline_uses_initial_allocations_that_drift():
    index = pd.date_range("2024-01-02", periods=4, freq="B")
    prices = pd.DataFrame(
        {"UP": [100, 110, 121, 133.1], "FLAT": [100, 100, 100, 100]},
        index=index,
    )

    result = run_volatility_target_backtest(
        prices,
        pd.Series({"UP": 0.5, "FLAT": 0.5}),
        lookback_days=2,
        target_volatility=1.0,
        rebalance_every_days=1,
        transaction_cost_bps=0,
    )

    assert result.baseline_cumulative_return == pytest.approx(0.1655)
