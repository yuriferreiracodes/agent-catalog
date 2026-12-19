import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'

type RunEvent = { at: string; stage: string; message: string }
type Run = {
  id: string
  kind: string
  origin: string | null
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  events?: RunEvent[]
  error: string | null
  result: {
    product: string
    version: number
    new_version: boolean
    counts: Record<string, number>
    private_found: number | null
    same_as_public: number | null
    noise_skipped: number | null
    named_by: string | null
  } | null
}
type ActionSummary = { id: string; name: string; category: string; visibility: string; effect: string; method: string; path: string }

const POLL_MS = 1500

function useRun(runId: string | null): Run | null {
  const [run, setRun] = useState<Run | null>(null)
  useEffect(() => {
    if (!runId) return
    let stop = false
    let timer: number | undefined
    async function poll() {
      try {
        const found = await api<Run>(`/api/discoveries/${runId}`)
        if (stop) return
        setRun(found)
        if (found.status === 'queued' || found.status === 'running') timer = window.setTimeout(() => void poll(), POLL_MS)
      } catch {
        if (!stop) timer = window.setTimeout(() => void poll(), POLL_MS)
      }
    }
    void poll()
    return () => {
      stop = true
      window.clearTimeout(timer)
    }
  }, [runId])
  return run
}

function Actions({ product }: { product: string }) {
  const [actions, setActions] = useState<ActionSummary[] | null>(null)
  useEffect(() => {
    Promise.all(
      ['private', 'both'].map((v) => api<ActionSummary[]>(`/api/catalogs/${product}/actions?visibility=${v}&limit=500`)),
    )
      .then(([priv, both]) => setActions([...priv, ...both]))
      .catch(() => setActions([]))
  }, [product])
  if (!actions) return <p className="muted">Loading actions…</p>
  if (actions.length === 0) return <p className="muted">No private actions in the catalog yet.</p>
  return (
    <table className="actions">
      <thead>
        <tr>
          <th>Action</th>
          <th>Label</th>
          <th>Call</th>
          <th>Effect</th>
        </tr>
      </thead>
      <tbody>
        {actions.map((a) => (
          <tr key={a.id}>
            <td>
              <strong>{a.name}</strong>
              <br />
              <code className="muted">{a.id}</code>
            </td>
            <td>
              <span className={`tag ${a.visibility}`}>{a.visibility}</span>
            </td>
            <td>
              <code>
                {a.method} {a.path}
              </code>
            </td>
            <td>{a.effect}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function PrivateDiscovery() {
  const [productUrl, setProductUrl] = useState('https://www.brevo.com')
  const [maxPages, setMaxPages] = useState(30)
  const [har, setHar] = useState<File | null>(null)
  const [runId, setRunId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const run = useRun(runId)
  const running = busy || run?.status === 'queued' || run?.status === 'running'

  async function start(request: () => Promise<Run>) {
    setBusy(true)
    setError(null)
    try {
      setRunId((await request()).id)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  function explore(e: FormEvent) {
    e.preventDefault()
    void start(() =>
      api<Run>('/api/discoveries/private', { method: 'POST', body: JSON.stringify({ product_url: productUrl, max_pages: maxPages }) }),
    )
  }

  function upload(e: FormEvent) {
    e.preventDefault()
    if (!har) return
    const url = `/api/discoveries/private/har?product_url=${encodeURIComponent(productUrl)}`
    // the file goes straight to our backend, which reads it in memory and never stores it
    void start(() => api<Run>(url, { method: 'POST', body: har }))
  }

  return (
    <section className="card">
      <h2>Private discovery</h2>
      <p className="muted">
        Find what a signed-in user can do in the web app that the public API does not offer. The app records the web app's own
        network calls, groups them into actions and saves a redacted capture for each one.
      </p>
      <label>
        Product URL
        <input value={productUrl} onChange={(e) => setProductUrl(e.target.value)} />
      </label>

      <h3>Option 1: auto-explore with my session</h3>
      <form onSubmit={explore} className="stack">
        <p className="muted">
          Needs a connected browser session (above). A headless browser opens the app with your session and visits its pages. It
          only opens links: no clicks, no forms. Links like logout or delete are skipped, and every write call is recorded but{' '}
          <strong>not sent</strong>, so your data does not change.
        </p>
        <div className="row">
          <label>
            Pages to visit
            <select value={maxPages} onChange={(e) => setMaxPages(Number(e.target.value))}>
              {[10, 30, 60, 100].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <button type="submit" disabled={running}>
            Explore with my session
          </button>
        </div>
      </form>

      <h3>Option 2: upload a HAR file</h3>
      <form onSubmit={upload} className="stack">
        <p className="muted">
          Use the app in your browser with DevTools open (Network tab), then right click a request &gt; Save all as HAR. Here you
          can also do writes on purpose (create a test contact…). The file holds your cookies: it is read in memory, never stored,
          and only redacted captures are saved. Delete the file after.
        </p>
        <div className="row">
          <input type="file" accept=".har,application/json" onChange={(e) => setHar(e.target.files?.[0] ?? null)} />
          <button type="submit" disabled={running || !har}>
            Upload and discover
          </button>
        </div>
      </form>

      {error && <p className="bad">{error}</p>}
      {run && (
        <div aria-live="polite">
          <h3>
            Run: <span className={run.status === 'failed' ? 'bad' : run.status === 'succeeded' ? 'good' : ''}>{run.status}</span>
          </h3>
          <ol className="events">
            {(run.events ?? []).map((ev, i) => (
              <li key={i}>
                <code>{ev.stage}</code> {ev.message}
              </li>
            ))}
          </ol>
          {run.error && <p className="bad">{run.error}</p>}
          {run.result && (
            <>
              <p>
                <strong>{run.result.private_found}</strong> business actions found ({run.result.same_as_public} are the same as a
                public action), {run.result.noise_skipped} endpoints skipped as noise, named by {run.result.named_by}. Catalog
                version {run.result.version}:{' '}
                {Object.entries(run.result.counts)
                  .map(([k, n]) => `${k} ${n}`)
                  .join(', ')}
                .
              </p>
              <Actions product={run.result.product} />
            </>
          )}
        </div>
      )}
    </section>
  )
}
