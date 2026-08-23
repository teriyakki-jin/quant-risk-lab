import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'

import { RiskAuditPanel } from './RiskAuditPanel'


describe('RiskAuditPanel', () => {
  it('renders audit status, concentration, and reproducibility id', () => {
    const html = renderToStaticMarkup(
      <RiskAuditPanel
        reproducibilityId="qrl_1234567890abcdef"
        audit={{
          overallStatus: 'PASS',
          checks: {
            dataQuality: { status: 'PASS', difference: 0 },
            weightValidation: { status: 'PASS', difference: 0 },
            calculationValidation: { status: 'PASS', difference: 0.00000001 },
            riskReconciliation: { status: 'PASS', difference: 0.00000002 },
          },
          concentration: { hhi: 0.255, effectiveAssets: 3.92, level: 'MODERATE' },
          largestRiskDriver: 'NVDA',
        }}
      />,
    )

    expect(html).toContain('RISK AUDIT')
    expect(html).toContain('qrl_1234567890abcdef')
    expect(html).toContain('MODERATE')
    expect(html).toContain('NVDA')
    expect(html).toContain('Copy ID')
    expect(html.match(/PASS/g)?.length).toBeGreaterThanOrEqual(5)
  })
})
