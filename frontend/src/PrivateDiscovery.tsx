import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'
import RunProgress from './RunProgress'
import type { Run } from './types'
import { isRunning, useRun } from './useRun'


export default function PrivateDiscovery({ onOpenCatalog }: { onOpenCatalog: () => void }) {
  const [productUrl, setProductUrl] = useState('https://www.brevo.com')
  const [maxPages, setMaxPages] = useState(30)
  const [mode, setMode] = useState<'ai' | 'links'>('ai')
  const [maxSteps, setMaxSteps] = useState(40)
  const [replace, setReplace] = useState(false)
  const [har, setHar] = useState<File | null>(null)
  const [started, setStarted] = useState<Run | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const run = useRun(started)
  const running = busy || isRunning(run)

  async function start(request: () => Promise<Run>) {
    setBusy(true)
    setError(null)
    try {
      setStarted(await request())
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  function explore(e: FormEvent) {
    e.preventDefault()
    void start(() =>
      api<Run>('/api/discoveries/private', {
        method: 'POST',
        body: JSON.stringify({ product_url: productUrl, mode, max_pages: maxPages, max_steps: maxSteps, replace }),
      }),
    )
  }

  function upload(e: FormEvent) {
    e.preventDefault()
    if (!har) return
    const url = `/api/discoveries/private/har?product_url=${encodeURIComponent(productUrl)}&replace=${replace}`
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

      <label className="inline">
        <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> Start fresh (drop private
        actions found before)
      </label>

      <h3>Option 1: explore with my session</h3>
      <form onSubmit={explore} className="stack">
        <p className="muted">
          Needs a connected browser session (Connect page). A headless browser opens the app with your session.{' '}
          <strong>AI-guided</strong>: an LLM looks at each screen and picks the next link, tab, menu or &quot;create&quot; form to
          open, like a user. <strong>Follow links</strong>: visits the app&apos;s links, no LLM. Safety: no typing, no form is
          submitted, nothing that looks like delete, send, pay or logout is clicked, and every write call is recorded but{' '}
          <strong>not sent</strong>, so your data does not change.
        </p>
        <div className="row">
          <label>
            Mode
            <select value={mode} onChange={(e) => setMode(e.target.value as 'ai' | 'links')}>
              <option value="ai">AI-guided (LLM)</option>
              <option value="links">Follow links</option>
            </select>
          </label>
          {mode === 'ai' && (
            <label>
              Max steps
              <select value={maxSteps} onChange={(e) => setMaxSteps(Number(e.target.value))}>
                {[20, 40, 80, 150].map((n) => (
                  <option key={n} value={n}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          )}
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
      {run && <RunProgress run={run} onOpenCatalog={onOpenCatalog} />}
    </section>
  )
}
