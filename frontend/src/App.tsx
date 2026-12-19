import { useEffect, useState } from 'react'
import Chat from './Chat'
import Connect from './Connect'
import PrivateDiscovery from './PrivateDiscovery'

type Health = {
  status: string
  env: string
  mongodb: string
  // actions per product, or "unreadable" when a catalog file is broken
  catalog: { products: Record<string, number | 'unreadable'> }
}

function catalogText(catalog: Health['catalog'] | undefined): string {
  const products = Object.entries(catalog?.products ?? {})
  if (products.length === 0) return 'no catalog yet'
  return products
    .map(([name, count]) => (count === 'unreadable' ? `${name}: cannot be read` : `${name}: ${count} actions`))
    .join(', ')
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    // /api/health answers 503 with a JSON body when MongoDB is down, so we read the body either way
    fetch('/api/health', { signal: controller.signal })
      .then((r) => r.json() as Promise<Health>)
      .then(setHealth)
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setError(e instanceof Error ? e.message : String(e))
      })
    return () => controller.abort()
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
            <li>Catalog: {catalogText(health.catalog)}</li>
          </ul>
        )}
      </section>
      <Connect />
      <PrivateDiscovery />
      <Chat />
    </main>
  )
}
