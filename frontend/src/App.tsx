import { useEffect, useMemo, useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { createPortfolio, runAnalysis, runBacktest } from './api/client'
import type { Analysis, Backtest, Point } from './api/client'
import { RiskAuditPanel } from './components/RiskAuditPanel'
import { normalizePositions, validatePositions } from './lib/portfolio'
import type { EditablePosition } from './lib/portfolio'
import { LOADING_STEPS, loadingStepAt } from './lib/loading'
import './styles.css'

const DEFAULT_POSITIONS: EditablePosition[] = [
  { symbol: 'AAPL', weightPercent: 30 },
  { symbol: 'MSFT', weightPercent: 25 },
  { symbol: 'NVDA', weightPercent: 20 },
  { symbol: 'SPY', weightPercent: 25 },
]

function isoDate(date: Date): string {
  return date.toISOString().slice(0, 10)
}

function percent(value: number): string {
  return new Intl.NumberFormat('en-US', {
    style: 'percent',
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(value)
}

function MetricCard({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <article className={`metric-card ${tone ?? ''}`}>
      <span>{label}</span>
      <strong>{value}</strong>
    </article>
  )
}

function mergeEquity(strategy: Point[], baseline: Point[]) {
  const baselineByDate = new Map(baseline.map((point) => [point.date, point.value]))
  return strategy.map((point) => ({
    date: point.date,
    strategy: point.value,
    baseline: baselineByDate.get(point.date),
  }))
}

function EmptyWorkbench() {
  return (
    <section className="empty-workbench reveal">
      <div className="empty-copy">
        <span className="overline">PORTFOLIO RISK / READY</span>
        <h1>Measure what<br />your returns <em>cost.</em></h1>
        <p>
          Institutional-style portfolio analytics with deterministic calculations,
          explainable risk attribution, and reproducible audit evidence.
        </p>
        <div className="method-tags">
          <span>Historical VaR</span><span>Component risk</span><span>Volatility targeting</span>
        </div>
      </div>
      <div className="empty-preview" aria-hidden="true">
        <div className="preview-status"><i /> SYSTEM READY</div>
        <div className="preview-score"><span>RISK SCORE</span><strong>—</strong></div>
        <div className="preview-grid">
          <span>MARKET DATA</span><b>CONNECTED</b>
          <span>ENGINE</span><b>GS QUANT</b>
          <span>VALIDATION</span><b>4 CHECKS</b>
        </div>
      </div>
    </section>
  )
}

export default function App() {
  const today = useMemo(() => new Date(), [])
  const yearAgo = useMemo(() => {
    const value = new Date(today)
    value.setFullYear(value.getFullYear() - 1)
    return value
  }, [today])
  const [name, setName] = useState('Tech Growth')
  const [positions, setPositions] = useState(DEFAULT_POSITIONS)
  const [startDate, setStartDate] = useState(isoDate(yearAgo))
  const [endDate, setEndDate] = useState(isoDate(today))
  const [portfolioId, setPortfolioId] = useState<string>()
  const [analysis, setAnalysis] = useState<Analysis>()
  const [backtest, setBacktest] = useState<Backtest>()
  const [error, setError] = useState<string>()
  const [loading, setLoading] = useState(false)
  const [loadingStep, setLoadingStep] = useState(0)

  const totalWeight = positions.reduce((sum, position) => sum + Number(position.weightPercent || 0), 0)
  const validWeight = Math.abs(totalWeight - 100) < 0.01

  useEffect(() => {
    if (!loading) return
    const timer = window.setInterval(() => {
      setLoadingStep((current) => Math.min(current + 1, LOADING_STEPS.length - 1))
    }, 700)
    return () => window.clearInterval(timer)
  }, [loading])

  const updatePosition = (index: number, patch: Partial<EditablePosition>) => {
    setPositions((current) => current.map((item, itemIndex) => (
      itemIndex === index ? { ...item, ...patch } : item
    )))
  }

  const analyze = async () => {
    const validationError = validatePositions(positions)
    if (validationError) {
      setError(validationError)
      return
    }
    setLoadingStep(0)
    setLoading(true)
    setError(undefined)
    try {
      const portfolio = await createPortfolio(name, normalizePositions(positions))
      setPortfolioId(portfolio.id)
      setAnalysis(await runAnalysis(portfolio.id, startDate, endDate))
      setBacktest(undefined)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Analysis failed.')
    } finally {
      setLoading(false)
    }
  }

  const backtestStrategy = async () => {
    if (!portfolioId) return
    setLoadingStep(0)
    setLoading(true)
    setError(undefined)
    try {
      setBacktest(await runBacktest(portfolioId, startDate, endDate))
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Backtest failed.')
    } finally {
      setLoading(false)
    }
  }

  const equityData = backtest
    ? mergeEquity(backtest.series.strategyEquity, backtest.series.baselineEquity)
    : []

  return (
    <div className="app-shell">
      <header className="product-bar">
        <div className="brand-lockup">
          <div className="brand-mark">Q</div>
          <strong>QuantRisk Lab</strong>
          <span>INSTITUTIONAL RISK WORKBENCH</span>
        </div>
        <div className="product-status"><i /> Market data online <span>v0.2</span></div>
      </header>

      <main className="workbench">
        <aside className="portfolio-rail">
          <div className="rail-heading">
            <div><span className="overline">PORTFOLIO</span><h2>Analysis setup</h2></div>
            <span>{positions.length} ASSETS</span>
          </div>

          <label className="field-label">Portfolio name
            <input value={name} onChange={(event) => setName(event.target.value)} />
          </label>

          <div className="asset-table-head"><span>Symbol</span><span>Allocation</span></div>
          <div className="asset-list">
            {positions.map((position, index) => (
              <div className="asset-row" key={`${index}-${position.symbol}`}>
                <input
                  className="ticker-field"
                  aria-label={`종목 ${index + 1}`}
                  value={position.symbol}
                  onChange={(event) => updatePosition(index, { symbol: event.target.value })}
                />
                <div className="allocation-field">
                  <input
                    aria-label={`비중 ${index + 1}`}
                    type="number"
                    min="0.01"
                    max="100"
                    step="0.01"
                    value={position.weightPercent}
                    onChange={(event) => updatePosition(index, { weightPercent: Number(event.target.value) })}
                  />
                  <span>%</span>
                </div>
                <button
                  type="button"
                  className="remove-asset"
                  aria-label={`${position.symbol} 삭제`}
                  onClick={() => setPositions((current) => current.filter((_, itemIndex) => itemIndex !== index))}
                >×</button>
              </div>
            ))}
          </div>
          <button
            type="button"
            className="add-asset"
            disabled={positions.length >= 20}
            onClick={() => setPositions((current) => [...current, { symbol: '', weightPercent: 0 }])}
          >+ Add position</button>

          <div className={`weight-summary ${validWeight ? 'valid' : 'invalid'}`}>
            <span>TOTAL WEIGHT</span><strong>{totalWeight.toFixed(2)}%</strong>
          </div>

          <div className="rail-section">
            <span className="overline">ANALYSIS WINDOW</span>
            <div className="date-fields">
              <label className="field-label">From<input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} /></label>
              <label className="field-label">To<input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} /></label>
            </div>
          </div>

          {error && <div className="error-message">{error}</div>}
          <button type="button" className="run-analysis" disabled={loading} onClick={analyze}>
            <span>{loading ? loadingStepAt(loadingStep) : 'Run risk analysis'}</span><b>{loading ? '•••' : '↗'}</b>
          </button>
          {loading && <div className="loading-track"><i style={{ width: `${(loadingStep + 1) * 20}%` }} /></div>}
          <p className="rail-disclaimer">Research use only. Not investment advice or a trading signal.</p>
        </aside>

        <section className="results-canvas">
          {loading && (
            <div className="loading-banner">
              <div><i /><span>{loadingStepAt(loadingStep)}</span></div>
              <small>{loadingStep + 1} / {LOADING_STEPS.length}</small>
            </div>
          )}
          {!analysis ? <EmptyWorkbench /> : (
            <div className="result-stack reveal">
              <div className="result-toolbar">
                <div><span className="overline">ANALYSIS COMPLETE</span><h1>{name}</h1></div>
                <div className="result-meta">
                  <span>{analysis.data.source}</span>
                  <span>{analysis.data.observationCount} observations</span>
                  <strong className="audit-badge">AUDIT {analysis.riskAudit.overallStatus}</strong>
                </div>
              </div>

              <section className="metric-hierarchy">
                <article className="hero-metric positive">
                  <span>CUMULATIVE RETURN</span>
                  <strong>{percent(analysis.metrics.cumulativeReturn)}</strong>
                  <small>{analysis.data.actualStartDate} — {analysis.data.actualEndDate}</small>
                </article>
                <div className="supporting-metrics">
                  <MetricCard label="Annual volatility" value={percent(analysis.metrics.annualVolatility)} />
                  <MetricCard label="Maximum drawdown" value={percent(analysis.metrics.maximumDrawdown)} tone="negative" />
                  <MetricCard label="Sharpe ratio" value={analysis.metrics.sharpeRatio.toFixed(2)} />
                  <MetricCard label="95% Historical VaR" value={percent(analysis.metrics.historicalVar95)} tone="negative" />
                </div>
              </section>

              <RiskAuditPanel reproducibilityId={analysis.reproducibilityId} audit={analysis.riskAudit} />

              <section className="data-panel chart-panel">
                <div className="panel-heading">
                  <div><span className="overline">PERFORMANCE</span><h3>Portfolio growth</h3></div>
                  <span>DAILY · USD</span>
                </div>
                <ResponsiveContainer width="100%" height={310}>
                  <LineChart data={analysis.series.cumulativeReturn}>
                    <CartesianGrid stroke="rgba(122, 145, 151, .12)" vertical={false} />
                    <XAxis dataKey="date" minTickGap={52} stroke="#58666b" tickLine={false} axisLine={false} />
                    <YAxis tickFormatter={percent} stroke="#58666b" tickLine={false} axisLine={false} />
                    <Tooltip formatter={(value) => percent(Number(value))} />
                    <Line type="monotone" dataKey="value" stroke="#c8ff3d" dot={false} strokeWidth={2.2} />
                  </LineChart>
                </ResponsiveContainer>
              </section>

              <div className="insight-grid">
                <section className="data-panel risk-driver-panel">
                  <div className="panel-heading"><div><span className="overline">ATTRIBUTION</span><h3>Risk contribution</h3></div><span>COMPONENT VOL</span></div>
                  <div className="risk-bars">
                    {analysis.riskContributions.map((item) => (
                      <div key={item.symbol}>
                        <div><strong>{item.symbol}</strong><span>{percent(item.contributionPercent)}</span></div>
                        <i><b style={{ width: `${Math.max(0, item.contributionPercent) * 100}%` }} /></i>
                      </div>
                    ))}
                  </div>
                </section>

                <section className="data-panel concentration-panel">
                  <span className="overline">CONCENTRATION</span>
                  <div className="concentration-value"><strong>{analysis.riskAudit.concentration.level}</strong><span>HHI {analysis.riskAudit.concentration.hhi.toFixed(3)}</span></div>
                  <div className="effective-assets"><span>Effective assets</span><strong>{analysis.riskAudit.concentration.effectiveAssets.toFixed(2)}</strong></div>
                  <p><b>{analysis.riskAudit.largestRiskDriver}</b> is the largest marginal risk driver.</p>
                </section>

                <section className="data-panel correlation-panel">
                  <div className="panel-heading"><div><span className="overline">DEPENDENCY</span><h3>Return correlation</h3></div><span>1D</span></div>
                  <table><tbody>
                    {Object.entries(analysis.correlation).map(([symbol, values]) => (
                      <tr key={symbol}><th>{symbol}</th>{Object.entries(values).map(([column, value]) => (
                        <td key={column} title={`${symbol}/${column}`}>{value.toFixed(2)}</td>
                      ))}</tr>
                    ))}
                  </tbody></table>
                </section>
              </div>

              <section className="strategy-callout">
                <div><span className="overline">VOLATILITY TARGET · 15%</span><h3>Test a rules-based risk overlay.</h3><p>Reduce risky exposure when realized volatility moves above target.</p></div>
                <button type="button" disabled={loading} onClick={backtestStrategy}>Run backtest <span>→</span></button>
              </section>

              {backtest && (
                <section className="data-panel chart-panel">
                  <div className="panel-heading">
                    <div><span className="overline">BACKTEST</span><h3>Strategy vs Buy & Hold</h3></div>
                    <span>{percent(backtest.metrics.strategyCumulativeReturn)} / {percent(backtest.metrics.baselineCumulativeReturn)}</span>
                  </div>
                  <ResponsiveContainer width="100%" height={290}>
                    <LineChart data={equityData}>
                      <CartesianGrid stroke="rgba(122, 145, 151, .12)" vertical={false} />
                      <XAxis dataKey="date" minTickGap={52} stroke="#58666b" tickLine={false} axisLine={false} />
                      <YAxis stroke="#58666b" tickLine={false} axisLine={false} />
                      <Tooltip /><Legend />
                      <Line dataKey="strategy" stroke="#c8ff3d" dot={false} strokeWidth={2.2} />
                      <Line dataKey="baseline" stroke="#738087" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </section>
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
