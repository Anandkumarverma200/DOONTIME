import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'

const modules = {
  predictions: {
    eyebrow: 'MODEL OUTPUT',
    title: 'AI failure prediction',
    description: 'Failure risk estimates and maintenance recommendations.',
    short: 'Failure predictions',
    detail: 'The trained model is available in the ML workspace, but the Flask API does not expose predictions yet.',
    next: 'Phase 8',
    icon: 'AI',
    href: '/machines',
    link: 'Review recorded machine data',
  },
  anomalies: {
    eyebrow: 'OPERATING BEHAVIOR',
    title: 'Anomaly detection',
    description: 'Unusual sensor behavior, separate from predicted failure risk.',
    short: 'Anomaly results',
    detail: 'The Isolation Forest is implemented, but anomaly results and alerts are not available through the API yet.',
    next: 'Phase 8',
    icon: 'AN',
    href: '/machines',
    link: 'Review recorded machine data',
  },
  maintenance: {
    eyebrow: 'WORK MANAGEMENT',
    title: 'Maintenance management',
    description: 'Work orders, ownership, and maintenance history.',
    short: 'Maintenance work orders',
    detail: 'The database schema is prepared, but work-order creation and lifecycle endpoints have not been implemented.',
    next: 'Phase 9',
    icon: 'WO',
    href: '/machines',
    link: 'View registered machines',
  },
  analytics: {
    eyebrow: 'OPERATIONAL INSIGHTS',
    title: 'Analytics & reports',
    description: 'Failure, anomaly, downtime, and maintenance reporting.',
    short: 'Analytics and reports',
    detail: 'No analytics or report-export API is available. This page will show real application data once those endpoints are implemented.',
    next: 'Phases 8–10',
    icon: 'RP',
    href: '/machines',
    link: 'View registered machines',
  },
}

export default function ModulePlaceholderPage({ module }) {
  const content = modules[module]

  return (
    <>
      <PageHeader
        eyebrow={content.eyebrow}
        title={content.title}
        description={content.description}
      />
      <section className="module-placeholder">
        <div className="module-placeholder-orbit">
          <div className="module-placeholder-icon">{content.icon}</div>
          <span className="orbit orbit-one" />
          <span className="orbit orbit-two" />
        </div>
        <div className="module-placeholder-copy">
          <span className="status-pill status-amber">NOT INTEGRATED</span>
          <h2>{content.short} are not available yet</h2>
          <p>{content.detail}</p>
          <div className="module-next-step">
            <span className="readiness-indicator pending" />
            <span>Planned for <strong>{content.next}</strong></span>
          </div>
          <Link className="button button-secondary" to={content.href}>{content.link} <span>→</span></Link>
        </div>
      </section>
    </>
  )
}
