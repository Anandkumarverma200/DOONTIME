export default function MetricCard({ label, value, detail, icon, tone = 'blue', unavailable }) {
  return (
    <article className={`metric-card metric-${tone}`}>
      <div className="metric-top">
        <span className="metric-label">{label}</span>
        <span className="metric-icon" aria-hidden="true">{icon}</span>
      </div>
      <div className="metric-value-row">
        <strong>{unavailable ? '—' : value}</strong>
        {unavailable && <span className="metric-unavailable">Not integrated</span>}
      </div>
      <p>{detail}</p>
    </article>
  )
}
