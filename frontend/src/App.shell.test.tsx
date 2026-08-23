import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'

import App from './App'
import { loadingStepAt } from './lib/loading'


describe('Institutional fintech workbench shell', () => {
  it('renders a compact product bar and live portfolio summary', () => {
    const html = renderToStaticMarkup(<App />)

    expect(html).toContain('INSTITUTIONAL RISK WORKBENCH')
    expect(html).toContain('Market data online')
    expect(html).toContain('TOTAL WEIGHT')
    expect(html).toContain('100.00%')
    expect(html).not.toContain('시장 예측이 아니라')
  })

  it('maps elapsed loading time to deterministic analysis stages', () => {
    expect(loadingStepAt(0)).toBe('Fetching market data')
    expect(loadingStepAt(1)).toBe('Normalizing prices')
    expect(loadingStepAt(2)).toBe('Calculating portfolio risk')
    expect(loadingStepAt(3)).toBe('Cross-validating results')
    expect(loadingStepAt(10)).toBe('Finalizing risk audit')
  })
})
