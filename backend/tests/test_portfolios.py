from uuid import UUID

VALID_PORTFOLIO = {
    "name": "Tech Growth",
    "baseCurrency": "USD",
    "positions": [
        {"symbol": "aapl", "weight": 0.30},
        {"symbol": "MSFT", "weight": 0.25},
        {"symbol": "nvda", "weight": 0.20},
        {"symbol": "SPY", "weight": 0.25},
    ],
}


def test_create_and_get_portfolio(client):
    created = client.post("/api/v1/portfolios", json=VALID_PORTFOLIO)

    assert created.status_code == 201
    body = created.json()
    UUID(body["id"])
    assert body["name"] == "Tech Growth"
    assert body["baseCurrency"] == "USD"
    assert [position["symbol"] for position in body["positions"]] == [
        "AAPL",
        "MSFT",
        "NVDA",
        "SPY",
    ]
    assert sum(position["weight"] for position in body["positions"]) == 1.0

    fetched = client.get(f"/api/v1/portfolios/{body['id']}")

    assert fetched.status_code == 200
    assert fetched.json() == body


def test_list_portfolios(client):
    first = client.post("/api/v1/portfolios", json=VALID_PORTFOLIO).json()
    second_payload = {
        "name": "Core",
        "baseCurrency": "USD",
        "positions": [{"symbol": "SPY", "weight": 1.0}],
    }
    second = client.post("/api/v1/portfolios", json=second_payload).json()

    response = client.get("/api/v1/portfolios")

    assert response.status_code == 200
    assert response.json() == [first, second]


def test_update_portfolio_replaces_positions(client):
    portfolio_id = client.post("/api/v1/portfolios", json=VALID_PORTFOLIO).json()["id"]
    payload = {
        "name": "Balanced Core",
        "baseCurrency": "USD",
        "positions": [
            {"symbol": "SPY", "weight": 0.6},
            {"symbol": "TLT", "weight": 0.4},
        ],
    }

    response = client.put(f"/api/v1/portfolios/{portfolio_id}", json=payload)

    assert response.status_code == 200
    assert response.json()["name"] == "Balanced Core"
    assert response.json()["positions"] == payload["positions"]


def test_rejects_weight_sum_other_than_one(client):
    payload = VALID_PORTFOLIO | {
        "positions": [
            {"symbol": "AAPL", "weight": 0.5},
            {"symbol": "MSFT", "weight": 0.4},
        ]
    }

    response = client.post("/api/v1/portfolios", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert "sum to 1.0" in body["message"]
    assert body["requestId"]


def test_rejects_duplicate_symbols_after_normalization(client):
    payload = VALID_PORTFOLIO | {
        "positions": [
            {"symbol": "spy", "weight": 0.5},
            {"symbol": "SPY", "weight": 0.5},
        ]
    }

    response = client.post("/api/v1/portfolios", json=payload)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert "unique" in response.json()["message"]


def test_returns_standard_not_found_error(client):
    response = client.get("/api/v1/portfolios/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json()["code"] == "portfolio_not_found"
    assert response.json()["requestId"]


def test_rejects_blank_portfolio_name(client):
    response = client.post("/api/v1/portfolios", json=VALID_PORTFOLIO | {"name": "   "})

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
