import { useEffect, useState } from 'react'

type Health = {
  status: string
  env: string
  mongodb: string
  catalog: { path: string; found: boolean; actions?: number }
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/health')
      .then((r) => r.json() as Promise<Health>)
      .then(setHealth)
      .catch((e: unknown) => setError(String(e)))
  }, [])

  return (
    <main className="page">
      <h1>Agent Catalog</h1>
      <p className="muted">Discover what users can do in a product and turn it into actions an AI agent can run.</p>
      <section className="card" aria-live="polite">
        <h2>System status</h2>
        {error && <p className="bad">Backend not reachable: {error}</p>}
        {!health && !error && <p className="muted">Checking…</p>}
        {health && (
          <ul>
            <li>
              API: <strong className={health.status === 'ok' ? 'good' : 'bad'}>{health.status}</strong> ({health.env})
            </li>
            <li>
              MongoDB: <strong className={health.mongodb === 'ok' ? 'good' : 'bad'}>{health.mongodb}</strong>
            </li>
            <li>
              Catalog: {health.catalog.found ? `${health.catalog.actions} actions` : 'not found'}
            </li>
          </ul>
        )}
      </section>
    </main>
  )
}
