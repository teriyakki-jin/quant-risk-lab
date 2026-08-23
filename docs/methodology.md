# Calculation methodology

모든 API 비율은 소수로 반환합니다. 예를 들어 `0.173`은 `17.3%`입니다.

## Market data

- Yahoo Finance의 일별 Adjusted Close를 사용합니다.
- 모든 종목에 가격이 존재하는 공통 거래일만 사용합니다.
- 최소 60개 공통 관측치가 필요합니다.
- 미국 주식·ETF, USD, Long-only 포트폴리오만 지원합니다.

## Returns and volatility

- 단순수익률: `r[t] = price[t] / price[t-1] - 1`
- 포트폴리오 수익률: `r[p] = weights · asset_returns`
- 연환산 계수: 252거래일
- 실현 변동성은 GS Quant의 rolling volatility를 사용하고 percentage point 출력을 decimal로 변환합니다.
- Sharpe Ratio의 무위험수익률은 v0.1에서 0%입니다.

## Historical VaR

1일 95% Historical VaR는 포트폴리오 일별 수익률의 5% 분위수입니다. 손실 임계값이므로 일반적으로 음수입니다.

## Risk contribution

연환산 공분산 행렬을 `Σ`, 비중을 `w`, 포트폴리오 변동성을 `σp`라고 하면 다음과 같습니다.

```text
σp = sqrt(wᵀΣw)
component_i = w_i × (Σw)_i / σp
contribution_percent_i = component_i / σp
```

구성요소 변동성 기여도의 합은 수치 허용오차 내에서 포트폴리오 변동성과 일치해야 합니다.

## Risk Audit and reproducibility

- 가격 행렬은 날짜·심볼 순서를 정규화한 뒤 SHA-256 snapshot hash를 생성합니다.
- 계산 버전, snapshot hash, 정렬된 비중, rolling window, VaR confidence를 함께 fingerprint해 Reproducibility ID를 만듭니다.
- GS Quant를 사용한 결과를 독립 NumPy/Pandas 수식으로 다시 계산합니다.
- 누적수익률, 연환산 변동성, 최대 낙폭, Historical VaR의 최대 차이가 `1e-10` 이하여야 `PASS`입니다.
- Component risk 합계와 포트폴리오 변동성의 차이도 `1e-10` 이하인지 검사합니다.
- HHI는 `Σ weight²`, 유효 종목 수는 `1 / HHI`로 계산합니다.

## Volatility-target backtest

```text
risk_scale = min(1, target_volatility / trailing_realized_volatility)
```

- 신호는 하루 지연해 적용하여 look-ahead를 방지합니다.
- 기본 리밸런싱 주기는 5거래일입니다.
- 축소된 위험자산 비중의 나머지는 수익률 0%인 현금으로 간주합니다.
- 거래비용은 위험 비중 turnover에 basis point 단위로 적용합니다.
- 기준선은 최초 비중으로 매수한 뒤 보유하여 비중이 자연스럽게 변하는 Buy & Hold입니다.

## Limitations

생존편향, 세금, 시장충격, 배당 재투자 방식 차이, 데이터 공급자 오류가 결과에 영향을 줄 수 있습니다. 본 프로젝트는 교육·분석용이며 투자 자문이나 실거래 시스템이 아닙니다.
