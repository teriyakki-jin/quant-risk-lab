from datetime import date

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


class FixtureMarketDataProvider:
    source = "fixture"

    def get_adjusted_close(
        self, symbols: list[str], start_date: date, end_date: date
    ) -> pd.DataFrame:
        index = pd.date_range(start_date, end_date, freq="B")
        steps = np.arange(len(index), dtype=float)
        data = {
            symbol: 100 + steps * (0.08 + position * 0.03) + np.sin(steps / (3 + position))
            for position, symbol in enumerate(symbols)
        }
        return pd.DataFrame(data, index=index)


def _portfolio(client: TestClient) -> str:
    response = client.post(
        "/api/v1/portfolios",
        json={
            "name": "Risk API Test",
            "baseCurrency": "USD",
            "positions": [
                {"symbol": "AAPL", "weight": 0.3},
                {"symbol": "MSFT", "weight": 0.25},
                {"symbol": "NVDA", "weight": 0.2},
                {"symbol": "SPY", "weight": 0.25},
            ],
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_analysis_api_uses_injected_provider_and_persists_result(tmp_path):
    app = create_app(
        database_url=f"sqlite:///{(tmp_path / 'analysis.db').as_posix()}",
        market_data_provider=FixtureMarketDataProvider(),
    )
    with TestClient(app) as client:
        portfolio_id = _portfolio(client)

        response = client.post(
            f"/api/v1/portfolios/{portfolio_id}/analyses",
            json={
                "startDate": "2024-01-02",
                "endDate": "2024-06-28",
                "rollingWindow": 20,
                "varConfidence": 0.95,
            },
        )

        assert response.status_code == 201
        body = response.json()
        assert body["portfolioId"] == portfolio_id
        assert body["data"]["source"] == "fixture"
        assert body["data"]["observationCount"] >= 60
        assert len(body["data"]["snapshotHash"]) == 64
        assert body["calculationVersion"] == "qrl-analytics-0.2.0"
        assert body["reproducibilityId"].startswith("qrl_")
        assert body["riskAudit"]["overallStatus"] == "PASS"
        assert body["riskAudit"]["checks"]["calculationValidation"]["status"] == "PASS"
        assert body["riskAudit"]["concentration"]["level"] in {
            "LOW",
            "MODERATE",
            "HIGH",
        }
        assert body["riskAudit"]["largestRiskDriver"] in {"AAPL", "MSFT", "NVDA", "SPY"}
        assert body["metrics"]["annualVolatility"] >= 0
        assert body["metrics"]["maximumDrawdown"] <= 0
        contribution_total = sum(item["contributionPercent"] for item in body["riskContributions"])
        assert contribution_total == pytest.approx(1.0)
        assert len(body["series"]["cumulativeReturn"]) > 20

        fetched = client.get(f"/api/v1/analyses/{body['id']}")
        assert fetched.status_code == 200
        assert fetched.json() == body


def test_analysis_rejects_too_little_market_history(tmp_path):
    app = create_app(
        database_url=f"sqlite:///{(tmp_path / 'short.db').as_posix()}",
        market_data_provider=FixtureMarketDataProvider(),
    )
    with TestClient(app) as client:
        portfolio_id = _portfolio(client)
        response = client.post(
            f"/api/v1/portfolios/{portfolio_id}/analyses",
            json={"startDate": "2024-01-02", "endDate": "2024-01-31"},
        )

    assert response.status_code == 422
    assert response.json()["code"] == "insufficient_market_data"


def test_stress_and_backtest_api_flows(tmp_path):
    app = create_app(
        database_url=f"sqlite:///{(tmp_path / 'risk.db').as_posix()}",
        market_data_provider=FixtureMarketDataProvider(),
    )
    with TestClient(app) as client:
        portfolio_id = _portfolio(client)
        stress = client.post(
            f"/api/v1/portfolios/{portfolio_id}/stress-tests",
            json={
                "name": "Technology selloff",
                "shocks": {"AAPL": -0.1, "MSFT": -0.12, "NVDA": -0.2, "SPY": -0.08},
            },
        )
        backtest = client.post(
            f"/api/v1/portfolios/{portfolio_id}/backtests",
            json={
                "startDate": "2024-01-02",
                "endDate": "2024-06-28",
                "lookbackDays": 20,
                "targetVolatility": 0.15,
                "rebalanceEveryDays": 5,
                "transactionCostBps": 5,
            },
        )

        assert stress.status_code == 201
        assert stress.json()["portfolioReturn"] == pytest.approx(-0.12)
        assert stress.json()["largestLossSymbol"] == "NVDA"
        assert client.get(f"/api/v1/stress-tests/{stress.json()['id']}").status_code == 200

        assert backtest.status_code == 201
        assert "strategyCumulativeReturn" in backtest.json()["metrics"]
        assert "baselineCumulativeReturn" in backtest.json()["metrics"]
        assert client.get(f"/api/v1/backtests/{backtest.json()['id']}").status_code == 200
