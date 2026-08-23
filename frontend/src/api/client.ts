import type { ApiPosition } from '../lib/portfolio'


const API_BASE = import.meta.env.VITE_API_URL ?? '/api/v1'

export interface Point {
  date: string
  value: number
}

export interface Analysis {
  id: string
  portfolioId: string
  calculationVersion: string
  reproducibilityId: string
  data: {
    source: string
    snapshotHash: string
    actualStartDate: string
    actualEndDate: string
    observationCount: number
  }
  metrics: {
    cumulativeReturn: number
    annualVolatility: number
    maximumDrawdown: number
    sharpeRatio: number
    historicalVar95: number
  }
  riskContributions: Array<{
    symbol: string
    volatilityContribution: number
    contributionPercent: number
  }>
  riskAudit: RiskAudit
  correlation: Record<string, Record<string, number>>
  series: {
    cumulativeReturn: Point[]
    rollingVolatility: Point[]
    drawdown: Point[]
  }
}

export interface AuditCheck {
  status: 'PASS' | 'FAIL'
  difference: number
  message?: string
}

export interface RiskAudit {
  overallStatus: 'PASS' | 'FAIL'
  checks: Record<string, AuditCheck>
  concentration: {
    hhi: number
    effectiveAssets: number
    level: 'LOW' | 'MODERATE' | 'HIGH'
  }
  largestRiskDriver: string
}

export interface Backtest {
  metrics: {
    strategyCumulativeReturn: number
    baselineCumulativeReturn: number
    annualVolatility: number
    maximumDrawdown: number
    turnover: number
    transactionCost: number
  }
  series: {
    strategyEquity: Point[]
    baselineEquity: Point[]
    riskScale: Point[]
  }
}

interface ApiErrorBody {
  message?: string
  requestId?: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as ApiErrorBody
    throw new Error(body.message ?? `API request failed (${response.status})`)
  }
  return response.json() as Promise<T>
}

export async function createPortfolio(name: string, positions: ApiPosition[]) {
  return request<{ id: string }>('/portfolios', {
    method: 'POST',
    body: JSON.stringify({ name, baseCurrency: 'USD', positions }),
  })
}

export async function runAnalysis(portfolioId: string, startDate: string, endDate: string) {
  return request<Analysis>(`/portfolios/${portfolioId}/analyses`, {
    method: 'POST',
    body: JSON.stringify({ startDate, endDate, rollingWindow: 20, varConfidence: 0.95 }),
  })
}

export async function runBacktest(portfolioId: string, startDate: string, endDate: string) {
  return request<Backtest>(`/portfolios/${portfolioId}/backtests`, {
    method: 'POST',
    body: JSON.stringify({
      startDate,
      endDate,
      lookbackDays: 20,
      targetVolatility: 0.15,
      rebalanceEveryDays: 5,
      transactionCostBps: 5,
    }),
  })
}
