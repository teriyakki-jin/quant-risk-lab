# QuantRisk Lab

[![CI](https://github.com/teriyakki-jin/quant-risk-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/teriyakki-jin/quant-risk-lab/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.116-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-20232A?logo=react)
![Coverage](https://img.shields.io/badge/backend%20coverage-93%25-72e3a3)

> 시장을 예측하는 대신, 포트폴리오가 수익을 위해 감수한 위험을 측정합니다.

공개 시장 데이터와 GS Quant의 로컬 시계열 분석을 결합한 포트폴리오 Risk Analytics Platform입니다. 수익률만 보여주는 투자 앱이 아니라, 위험 기여도·수치 교차검증·재현성 ID까지 제공하는 **검증 가능한 금융 분석 시스템**을 목표로 합니다.

![QuantRisk Lab audited portfolio risk dashboard](docs/images/quant-risk-lab-dashboard.png)

## Why this project is different

- **Prediction보다 risk management** — 방향성 예측 대신 변동성, 낙폭, VaR, 집중도를 함께 측정합니다.
- **설명 가능한 위험 귀속** — 공분산 기반 Component VaR 방식으로 종목별 위험 기여도를 분해합니다.
- **계산 결과를 다시 검증** — GS Quant 결과를 독립 NumPy/Pandas 계산과 대조해 오차를 검사합니다.
- **재현 가능한 분석** — 데이터 snapshot hash와 분석 파라미터로 Reproducibility ID를 생성합니다.
- **Look-ahead bias를 통제한 백테스트** — 변동성 신호를 하루 지연하고 거래비용과 turnover를 반영합니다.

## Analysis flow

```text
Portfolio weights
       │
       ▼
Yahoo Finance ──► normalized price snapshot ──► SHA-256
       │
       ▼
GS Quant adapter + NumPy/Pandas cross-check
       │
       ├── Return / Volatility / Drawdown / Historical VaR
       ├── Correlation / Component risk contribution
       ├── Stress scenarios / Concentration diagnostics
       └── Risk Audit + Reproducibility ID
       │
       ▼
Volatility-target backtest ──► FastAPI ──► React workbench
```

구성요소의 책임과 데이터 흐름은 [Architecture](docs/architecture.md), 계산식과 한계는 [Methodology](docs/methodology.md)에 정리했습니다.

## Implemented features

| Area | Capability |
| --- | --- |
| Portfolio | Long-only 미국 주식·ETF 비중 입력, 검증, 영속화 |
| Analytics | 누적수익률, 연환산 변동성, Sharpe, MDD, 1일 95% Historical VaR |
| Attribution | 상관관계, 공분산 기반 risk contribution, 최대 위험 기여 종목 |
| Diagnostics | HHI 집중도, 유효 종목 수, 데이터 품질 검사 |
| Audit | 4개 검증 항목, 독립 계산 교차검증, snapshot hash, 재현성 ID |
| Scenario | 사용자 정의 종목별 가격 충격 스트레스 테스트 |
| Backtest | 20일 실현 변동성 기반 15% volatility target, 거래비용 반영 |
| Delivery | FastAPI, React/TypeScript, PostgreSQL, Docker Compose, GitHub Actions |

기관 권한이 필요한 `GsSession`, Goldman Sachs Risk API, `GenericEngine`은 사용하지 않습니다. GS Quant standalone analytics와 자체 deterministic engine만 사용합니다.

## Quick start

Docker Desktop만 있으면 전체 스택을 실행할 수 있습니다.

```bash
git clone https://github.com/teriyakki-jin/quant-risk-lab.git
cd quant-risk-lab
docker compose up --build
```

| Service | URL |
| --- | --- |
| Risk workbench | <http://localhost:3001> |
| OpenAPI / Swagger | <http://localhost:8011/docs> |
| Readiness probe | <http://localhost:8011/health/ready> |
| PostgreSQL | `localhost:15433` |

기본 포트폴리오의 **Run risk analysis**를 누르면 실제 Yahoo Finance 데이터를 내려받아 결과와 Risk Audit를 생성합니다.

## Local development

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
$env:QRL_DATABASE_URL = "sqlite:///./quant-risk-lab.db"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8011
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Vite 개발 서버는 `/api` 요청을 `localhost:8011`로 프록시합니다.

## Quality gates

```powershell
cd backend
.\.venv\Scripts\ruff.exe format --check app tests
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-fail-under=80

cd ..\frontend
npm run lint
npm test
npm run build
npm run test:e2e   # Docker stack 실행 중 필요
```

- Backend: 27 tests, **93% coverage**
- Frontend: 8 unit/contract tests, **95% line coverage** on testable modules
- Browser: 실제 분석 요청부터 `AUDIT PASS`와 대시보드 렌더링까지 Playwright E2E 검증

## Tech stack

- Quant: GS Quant, pandas, NumPy
- Backend: Python 3.10, FastAPI, SQLAlchemy, Pydantic
- Frontend: React 19, TypeScript, Recharts, Vite
- Data: Yahoo Finance adjusted market data
- Infrastructure: PostgreSQL, Docker Compose, Nginx, GitHub Actions

## Scope and limitations

- 교육·소프트웨어 포트폴리오 목적이며 투자 자문이나 매매 신호가 아닙니다.
- Yahoo Finance는 비공식 공개 데이터 공급자이므로 기관용 의사결정 데이터로 간주할 수 없습니다.
- 현재 VaR는 일별 수익률의 Historical VaR이며 fat-tail 모형이나 intraday liquidity risk를 포함하지 않습니다.
- 백테스트 결과는 과거 데이터에 기반하며 미래 성과를 보장하지 않습니다.

## Roadmap

- Factor exposure와 marginal VaR drill-down
- 다중 시나리오 라이브러리 및 stress loss waterfall
- 백테스트 sensitivity analysis와 benchmark 선택
- 계산 엔진만 호출하고 결과를 설명하는 read-only MCP analyst

## License

[MIT](LICENSE)
