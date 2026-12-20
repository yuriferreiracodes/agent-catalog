import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Bot, FileUp, Globe, Lock, Play, ShieldCheck } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import { splitUrls } from './format'
import RunProgress from './RunProgress'
import type { Run } from './types'
import { Alert, Badge, ErrorAlert, Panel, PageHead, Tabs } from './ui'
import { isRunning, useRun } from './useRun'

type Tab = 'public' | 'private'

/** The run of this kind started last: after a reload the page shows it again (and follows it if it still runs). */
function useStart(kind: Run['kind']) {
  const [started, setStarted] = useState<Run | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const run = useRun(started)
  useEffect(() => {
    let stop = false
    api<Run[]>('/api/discoveries?limit=20')
      .then((runs) => {
        const last = runs.find((r) => r.kind === kind)
        if (!stop && last) setStarted((current) => current ?? last)
      })
      .catch(() => undefined) // no history yet: nothing to show
    return () => {
      stop = true
    }
  }, [kind])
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
  return { run, error, running: busy || isRunning(run), start }
}

function ProgressPanel({ run, onOpenCatalog }: { run: Run | null; onOpenCatalog: () => void }) {
  if (!run) return null // shown once a discovery starts
  return (
    <Panel title="Progress">
      <RunProgress run={run} onOpenCatalog={onOpenCatalog} />
    </Panel>
  )
}

function PublicDiscovery({ ws }: { ws: Workspace }) {
  const [productUrl, setProductUrl] = useState(ws.version?.meta.product_url ?? '')
  const [specUrl, setSpecUrl] = useState('')
  const { run, error, running, start } = useStart('public')

  function submit(e: FormEvent) {
    e.preventDefault()
    // one URL or several (a product may publish more than one spec): one per line, or separated by spaces
    const body = { product_url: productUrl, spec_urls: splitUrls(specUrl) }
    void start(() => api<Run>('/api/discoveries', { method: 'POST', body: JSON.stringify(body) }))
  }

  return (
    <div className="stack">
      <Panel title="Public discovery" icon={<Globe size={16} />}>
        <p className="muted">
          Finds the product&apos;s documented API (OpenAPI specs) from its website, turns every operation into a catalog action and checks
          the result against the official spec. No account needed.
        </p>
        <form onSubmit={submit} className="stack">
          <label className="field">
            Product URL
            <input value={productUrl} onChange={(e) => setProductUrl(e.target.value)} placeholder="https://www.example.com" required />
          </label>
          <details className="box">
            <summary>Advanced settings</summary>
            <label className="field">
              OpenAPI URLs{' '}
              <span className="hint">Optional. Skips the search and reads these specs (or index pages of specs), one per line. With two specs, an operation in both comes from the first.</span>
              <textarea rows={2} value={specUrl} onChange={(e) => setSpecUrl(e.target.value)} placeholder="https://…/openapi.json" />
            </label>
          </details>
          <div className="row">
            <button type="submit" className="btn primary" disabled={running || !productUrl.trim()}>
              <Play size={16} /> Start discovery
            </button>
          </div>
        </form>
        <ErrorAlert error={error} />
      </Panel>
      <ProgressPanel run={run} onOpenCatalog={() => ws.go('catalog')} />
    </div>
  )
}

function PrivateDiscovery({ ws }: { ws: Workspace }) {
  const [productUrl, setProductUrl] = useState(ws.version?.meta.product_url ?? '')
  const [mode, setMode] = useState<'ai' | 'links'>('ai')
  const [maxSteps, setMaxSteps] = useState(40)
  const [maxPages, setMaxPages] = useState(30)
  const [replace, setReplace] = useState(false)
  const [har, setHar] = useState<File | null>(null)
  const { run, error, running, start } = useStart('private')
  const session = ws.connection?.session
  const sessionOk = !!session && !session.expired && session.test.ok
  // with no catalog yet the app does not know the connection here: the server checks the session itself
  const known = ws.connection !== null
  const blocked = known && !sessionOk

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
    void start(() => api<Run>(url, { method: 'POST', body: har, headers: { 'content-type': 'application/octet-stream' } }))
  }

  const fresh = (
    <label className="check small">
      <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> Start fresh: drop private actions found before
    </label>
  )

  return (
    <div className="stack">
      <p className="muted">
        Finds what a signed-in user can do in the web app that the public API does not offer: the app records the web app&apos;s own
        network calls, groups them into business actions and saves a redacted capture for each one.
      </p>
      <label className="field" style={{ maxWidth: 520 }}>
        Product URL
        <input value={productUrl} onChange={(e) => setProductUrl(e.target.value)} placeholder="https://www.example.com" />
      </label>
      <div className="grid cols-2">
        <Panel title="AI-guided exploration" icon={<Bot size={16} />} actions={sessionOk ? <Badge tone="success">Session ready</Badge> : known ? <Badge tone="warning">Needs a session</Badge> : <Badge>Session checked on start</Badge>}>
          {blocked && (
            <Alert tone="warning">
              Connect a browser session first.{' '}
              <button type="button" className="btn link" onClick={() => ws.go('connections')}>
                Open Connections
              </button>
            </Alert>
          )}
          <form onSubmit={explore} className="stack">
            <p className="small muted">
              A headless browser opens the app with your session. <strong>AI-guided</strong>: an LLM looks at each screen and picks the next
              link, tab or menu, like a user. <strong>Follow links</strong>: visits the app&apos;s links, no LLM.
            </p>
            <div className="row">
              <label className="field">
                Mode
                <select value={mode} onChange={(e) => setMode(e.target.value as 'ai' | 'links')}>
                  <option value="ai">AI-guided (LLM)</option>
                  <option value="links">Follow links</option>
                </select>
              </label>
            </div>
            <details className="box">
              <summary>Advanced settings</summary>
              <div className="stack">
                <div className="row">
                  {mode === 'ai' && (
                    <label className="field">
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
                  <label className="field">
                    Pages to visit
                    <select value={maxPages} onChange={(e) => setMaxPages(Number(e.target.value))}>
                      {[10, 30, 60, 100].map((n) => (
                        <option key={n} value={n}>
                          {n}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {fresh}
              </div>
            </details>
            <details className="box">
              <summary>
                <ShieldCheck size={14} /> Safety policy
              </summary>
              <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
                <li>No typing, and no form is submitted.</li>
                <li>Nothing that looks like delete, send, pay, upgrade or logout is clicked.</li>
                <li>Every write call is recorded but not sent, so your data does not change.</li>
                <li>The LLM only proposes the next step; the safety policy decides.</li>
              </ul>
            </details>
            <div className="row">
              <button type="submit" className="btn primary" disabled={running || blocked || !productUrl.trim()}>
                <Play size={16} /> Explore with my session
              </button>
            </div>
          </form>
        </Panel>
        <Panel title="HAR import" icon={<FileUp size={16} />}>
          <form onSubmit={upload} className="stack">
            <p className="small muted">
              Use the app in your browser with DevTools open (Network tab), then right click a request &gt; Save all as HAR. Here you can
              also do writes on purpose, like creating a test item.
            </p>
            <label className="field">
              HAR file
              <input type="file" accept=".har,application/json" onChange={(e) => setHar(e.target.files?.[0] ?? null)} />
            </label>
            <Alert>
              <span className="small">
                <Lock size={12} /> The file holds your cookies: it is read in memory, never stored, and only redacted captures are saved.
                Delete the file after.
              </span>
            </Alert>
            <details className="box">
              <summary>Advanced settings</summary>
              {fresh}
            </details>
            <div className="row">
              <button type="submit" className="btn primary" disabled={running || !har || !productUrl.trim()}>
                <FileUp size={16} /> Upload and discover
              </button>
            </div>
          </form>
        </Panel>
      </div>
      <ErrorAlert error={error} />
      <ProgressPanel run={run} onOpenCatalog={() => ws.go('catalog')} />
    </div>
  )
}

export default function Discovery({ ws }: { ws: Workspace }) {
  const [tab, setTab] = useState<Tab>('public')
  return (
    <>
      <PageHead title="Discovery" text="Build the catalog from the documented API (public) and from the signed-in web app (private)." />
      <Tabs
        label="Discovery kind"
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'public', label: 'Public discovery', icon: <Globe size={16} /> },
          { id: 'private', label: 'Private discovery', icon: <Lock size={16} /> },
        ]}
      />
      <div style={{ maxWidth: 1100 }}>
        {/* both stay mounted, so a running discovery keeps its progress when you switch tabs */}
        <div role="tabpanel" aria-labelledby="tab-public" hidden={tab !== 'public'}>
          <PublicDiscovery ws={ws} />
        </div>
        <div role="tabpanel" aria-labelledby="tab-private" hidden={tab !== 'private'}>
          <PrivateDiscovery ws={ws} />
        </div>
      </div>
    </>
  )
}
