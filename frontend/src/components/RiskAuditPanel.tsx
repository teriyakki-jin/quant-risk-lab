import type { RiskAudit } from '../api/client'


const CHECK_LABELS: Record<string, string> = {
  dataQuality: 'Data quality',
  weightValidation: 'Weight validation',
  calculationValidation: 'Calculation check',
  riskReconciliation: 'Risk reconciliation',
}

interface RiskAuditPanelProps {
  reproducibilityId: string
  audit: RiskAudit
}

export function RiskAuditPanel({ reproducibilityId, audit }: RiskAuditPanelProps) {
  const copyId = () => {
    void navigator.clipboard?.writeText(reproducibilityId)
  }

  return (
    <section className="audit-panel">
      <div className="audit-header">
        <div>
          <span className="eyebrow">RISK AUDIT</span>
          <h3>Calculation integrity</h3>
        </div>
        <strong className={`audit-overall ${audit.overallStatus.toLowerCase()}`}>
          {audit.overallStatus}
        </strong>
      </div>
      <div className="audit-layout">
        <div className="audit-checks">
          {Object.entries(audit.checks).map(([name, check]) => (
            <div key={name}>
              <span>{CHECK_LABELS[name] ?? name}</span>
              <strong className={check.status.toLowerCase()}>{check.status}</strong>
              <small>Δ {check.difference.toExponential(2)}</small>
            </div>
          ))}
        </div>
        <div className="audit-findings">
          <div><span>Concentration</span><strong>{audit.concentration.level}</strong></div>
          <div><span>Effective assets</span><strong>{audit.concentration.effectiveAssets.toFixed(2)}</strong></div>
          <div><span>Largest risk driver</span><strong>{audit.largestRiskDriver}</strong></div>
        </div>
      </div>
      <div className="reproducibility-id">
        <span>REPRODUCIBILITY ID</span><code>{reproducibilityId}</code>
        <button type="button" onClick={copyId}>Copy ID</button>
      </div>
    </section>
  )
}
