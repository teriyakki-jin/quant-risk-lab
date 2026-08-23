import pandas as pd
import pytest

from app.analytics.audit import build_risk_audit, create_snapshot_hash
from app.analytics.portfolio import analyze_portfolio


def _inputs() -> tuple[pd.DataFrame, pd.Series]:
    index = pd.date_range("2024-01-02", periods=80, freq="B")
    steps = pd.Series(range(80), index=index, dtype=float)
    prices = pd.DataFrame(
        {
            "AAPL": 100 + steps * 0.20 + (steps % 7) * 0.30,
            "MSFT": 100 + steps * 0.15 - (steps % 5) * 0.25,
            "NVDA": 100 + steps * 0.35 + (steps % 3) * 0.60,
            "SPY": 100 + steps * 0.10 + (steps % 11) * 0.10,
        },
        index=index,
    )
    weights = pd.Series({"AAPL": 0.30, "MSFT": 0.25, "NVDA": 0.20, "SPY": 0.25})
    return prices, weights


def test_snapshot_hash_is_deterministic_and_order_independent():
    prices, _ = _inputs()

    first = create_snapshot_hash(prices)
    reordered = create_snapshot_hash(prices[["SPY", "NVDA", "MSFT", "AAPL"]])

    assert first == reordered
    assert len(first) == 64
    changed = prices.copy()
    changed.iloc[-1, 0] += 0.01
    assert create_snapshot_hash(changed) != first


def test_risk_audit_cross_validates_calculations_and_reconciliation():
    prices, weights = _inputs()
    analysis = analyze_portfolio(prices, weights, rolling_window=20)

    audit = build_risk_audit(prices, weights, analysis)

    assert audit.overall_status == "PASS"
    assert audit.reproducibility_id.startswith("qrl_")
    assert audit.snapshot_hash == create_snapshot_hash(prices)
    assert audit.calculation_version == "qrl-analytics-0.2.0"
    assert audit.checks["dataQuality"].status == "PASS"
    assert audit.checks["weightValidation"].status == "PASS"
    assert audit.checks["calculationValidation"].status == "PASS"
    assert audit.checks["riskReconciliation"].status == "PASS"
    assert audit.checks["calculationValidation"].difference < 1e-12
    assert audit.checks["riskReconciliation"].difference < 1e-12


def test_reproducibility_identity_includes_analysis_parameters():
    prices, weights = _inputs()
    analysis_95 = analyze_portfolio(prices, weights, rolling_window=20, var_confidence=0.95)
    analysis_99 = analyze_portfolio(prices, weights, rolling_window=30, var_confidence=0.99)

    audit_95 = build_risk_audit(
        prices, weights, analysis_95, rolling_window=20, var_confidence=0.95
    )
    audit_99 = build_risk_audit(
        prices, weights, analysis_99, rolling_window=30, var_confidence=0.99
    )

    assert audit_95.reproducibility_id != audit_99.reproducibility_id
    assert audit_99.checks["calculationValidation"].status == "PASS"


def test_risk_audit_reports_concentration_and_largest_risk_driver():
    prices, weights = _inputs()
    analysis = analyze_portfolio(prices, weights, rolling_window=20)

    audit = build_risk_audit(prices, weights, analysis)

    assert audit.concentration.hhi == pytest.approx(0.255)
    assert audit.concentration.effective_assets == pytest.approx(1 / 0.255)
    assert audit.concentration.level == "MODERATE"
    assert audit.largest_risk_driver in weights.index


def test_audit_fails_when_analysis_result_does_not_reconcile():
    prices, weights = _inputs()
    analysis = analyze_portfolio(prices, weights, rolling_window=20)
    object.__setattr__(analysis, "annual_volatility", analysis.annual_volatility + 0.01)

    audit = build_risk_audit(prices, weights, analysis)

    assert audit.overall_status == "FAIL"
    assert audit.checks["calculationValidation"].status == "FAIL"
    assert audit.checks["riskReconciliation"].status == "FAIL"
