import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <section className="not-found-page">
      <span className="eyebrow">404 · ROUTE NOT FOUND</span>
      <h1>This page is outside the monitored perimeter.</h1>
      <p>The destination may have moved or is not part of this workspace.</p>
      <Link className="button button-primary" to="/">Return to dashboard</Link>
    </section>
  )
}
