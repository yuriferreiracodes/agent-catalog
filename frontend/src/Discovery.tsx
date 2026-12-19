import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'
import PrivateDiscovery from './PrivateDiscovery'
import RunProgress from './RunProgress'
import type { Run } from './types'
import { isRunning, useRun } from './useRun'

function PublicDiscovery({ onOpenCatalog }: { onOpenCatalog: () => void }) {
  const [productUrl, setProductUrl] = useState('https://www.brevo.com')
  const [specUrl, setSpecUrl] = useState('')
  const [started, setStarted] = useState<Run | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const run = useRun(started)

  async function start(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const body = { product_url: productUrl, spec_urls: specUrl.trim() ? [specUrl.trim()] : [] }
      setStarted(await api<Run>('/api/discoveries', { method: 'POST', body: JSON.stringify(body) }))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2>Public discovery</h2>
      <p className="muted">
        Finds the product&apos;s documented API (OpenAPI specs) from its website, turns every operation into a catalog action and
        checks the result against the official spec. No account needed.
      </p>
      <form onSubmit={(e) => void start(e)} className="stack">
        <label>
          Product URL
          <input value={productUrl} onChange={(e) => setProductUrl(e.target.value)} />
        </label>
        <label>
          OpenAPI URL (optional: skip the search)
          <input value={specUrl} onChange={(e) => setSpecUrl(e.target.value)} placeholder="https://…/openapi.json" />
        </label>
        <div className="row">
          <button type="submit" disabled={busy || isRunning(run)}>
            Start discovery
          </button>
        </div>
      </form>
      {error && <p className="bad">{error}</p>}
      {run && <RunProgress run={run} onOpenCatalog={onOpenCatalog} />}
    </section>
  )
}

export default function Discovery({ onOpenCatalog }: { onOpenCatalog: () => void }) {
  return (
    <>
      <PublicDiscovery onOpenCatalog={onOpenCatalog} />
      <PrivateDiscovery onOpenCatalog={onOpenCatalog} />
    </>
  )
}
