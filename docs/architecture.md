# Architecture

```text
React/Vite dashboard
        │ REST / JSON
        ▼
FastAPI application
  ├─ Portfolio API ───────────────┐
  ├─ Yahoo market-data adapter    │
  ├─ GS Quant adapter             ├─ PostgreSQL
  ├─ Portfolio analytics          │  portfolios + immutable run results
  ├─ Stress scenario engine       │
  └─ Local backtest engine ───────┘
```

## Boundaries

- `data/providers`: 공개 시장 데이터 공급자를 교체할 수 있는 경계입니다.
- `analytics/gs_quant_adapter.py`: GS Quant의 단위와 API 변화를 격리합니다.
- `analytics/audit.py`: 데이터 snapshot과 분석 파라미터를 fingerprint하고 독립 계산으로 결과를 검증합니다.
- `analytics`: 인증 없이 실행되는 결정론적 금융 계산입니다.
- `backtest`: 기관용 GS Risk API와 분리된 로컬 전략 엔진입니다.
- `api`: 계산 입력을 검증하고 실행 결과를 저장하는 전달 계층입니다.

현재 구현은 분석·스트레스·백테스트 실행 결과와 Risk Audit을 JSON snapshot으로 저장합니다. 가격 캐시와 Alembic migration은 다음 마일스톤에서 추가합니다.
