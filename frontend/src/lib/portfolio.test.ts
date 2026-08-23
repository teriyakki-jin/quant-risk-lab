import { describe, expect, it } from 'vitest'

import { normalizePositions, validatePositions } from './portfolio'


describe('portfolio validation', () => {
  it('normalizes ticker symbols and decimal weights', () => {
    expect(normalizePositions([
      { symbol: ' aapl ', weightPercent: 30 },
      { symbol: 'spy', weightPercent: 70 },
    ])).toEqual([
      { symbol: 'AAPL', weight: 0.3 },
      { symbol: 'SPY', weight: 0.7 },
    ])
  })

  it('requires weights to total exactly 100%', () => {
    expect(validatePositions([
      { symbol: 'AAPL', weightPercent: 40 },
      { symbol: 'SPY', weightPercent: 50 },
    ])).toBe('비중 합계는 100%여야 합니다.')
  })

  it('rejects duplicate symbols after normalization', () => {
    expect(validatePositions([
      { symbol: 'spy', weightPercent: 50 },
      { symbol: 'SPY', weightPercent: 50 },
    ])).toBe('중복된 종목이 있습니다.')
  })

  it('accepts a valid long-only portfolio', () => {
    expect(validatePositions([
      { symbol: 'AAPL', weightPercent: 30 },
      { symbol: 'MSFT', weightPercent: 25 },
      { symbol: 'NVDA', weightPercent: 20 },
      { symbol: 'SPY', weightPercent: 25 },
    ])).toBeNull()
  })

  it('enforces asset count, ticker format, and long-only bounds', () => {
    expect(validatePositions([])).toContain('1개 이상')
    expect(validatePositions([{ symbol: 'bad symbol', weightPercent: 100 }])).toContain('티커')
    expect(validatePositions([{ symbol: 'SPY', weightPercent: 0 }])).toContain('0%보다')
  })
})
