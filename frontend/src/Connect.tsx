import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { AppWindow, Cookie, KeyRound, RefreshCw, ShieldCheck, Trash } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import type { CheckInfo, ConnectionStatus } from './types'
import { ago, when } from './format'
import { Alert, Badge, ErrorAlert, Loading, PageHead, Panel } from './ui'

type ApiAuthOption = { id: string; kind: string; location: string; name: string; description: string; docs_url: string | null }
type AuthOptions = {
  product: string
  product_url: string
  catalog_found: boolean
  api: ApiAuthOption[]
  browser: { login_url: string | null; steps: string[] }
}

function Validation({ test }: { test: CheckInfo }) {
  return (
    <>
      <dt>Last validation</dt>
      <dd>
        <span className={test.ok ? 'good' : 'bad'}>{test.ok ? 'Working' : `Failed: ${test.detail}`}</span>{' '}
        <span className="muted">({ago(test.tested_at)})</span>
      </dd>
      <dt>Tested with</dt>
      <dd className="mono small wrap-any">{test.target}</dd>
    </>
  )
}

function StateBadge({ ok, expired, connected }: { ok: boolean; expired?: boolean; connected: boolean }) {
  if (!connected) return <Badge>Not connected</Badge>
  if (expired) return <Badge tone="warning">Expired</Badge>
  return ok ? <Badge tone="success">Connected</Badge> : <Badge tone="danger">Failing</Badge>
}

function ApiKeyForm({ option, status, onSaved }: { option: ApiAuthOption; status: ConnectionStatus; onSaved: (s: ConnectionStatus) => void }) {
  const [key, setKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function save(useEnv: boolean) {
    setBusy(true)
    setError(null)
    try {
      const body = useEnv ? { method_id: option.id, use_env: true } : { method_id: option.id, api_key: key }
      onSaved(await api<ConnectionStatus>(`/api/connections/${status.product}/api-key`, { method: 'PUT', body: JSON.stringify(body) }))
      setKey('') // the key is not kept in the page
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    void save(false)
  }

  return (
    <form onSubmit={submit} className="stack">
      <div className="small">
        <p>
          <strong>Which key:</strong> an API key for the product&apos;s public API, sent in the {option.location} <code>{option.name}</code>.
          {option.description && <span className="muted"> The spec says: {option.description}</span>}
        </p>
        <p>
          <strong>Where to get it:</strong>{' '}
          {option.docs_url ? (
            <a href={option.docs_url} target="_blank" rel="noreferrer">
              the product&apos;s authentication docs
            </a>
          ) : (
            'your account settings in the product (API keys).'
          )}{' '}
          <span className="muted">Paste it here, never in the chat: it is tested with one read-only call, then stored encrypted on the server.</span>
        </p>
      </div>
      <label className="field">
        {status.api_key ? 'Replace the API key' : 'API key'}
        <input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Paste your API key" />
      </label>
      <div className="row">
        <button type="submit" className="btn primary" disabled={busy || !key.trim()}>
          {busy ? 'Testing…' : 'Test and save'}
        </button>
        {status.env_api_key_available && (
          <button type="button" className="btn" disabled={busy} onClick={() => void save(true)}>
            Use the key from the server environment
          </button>
        )}
      </div>
      <ErrorAlert error={error} />
      <details className="box">
        <summary>Technical details</summary>
        <dl className="kv small">
          <dt>Method</dt>
          <dd>{option.id}</dd>
          <dt>Sent as</dt>
          <dd>
            {option.location} <code>{option.name}</code>
          </dd>
          <dt>Test</dt>
          <dd>One read-only call from the catalog, before the key is saved.</dd>
        </dl>
      </details>
    </form>
  )
}

type BrowserLoginStatus = {
  product: string | null
  state: 'idle' | 'starting' | 'waiting' | 'connected' | 'failed' | 'cancelled'
  detail: string
  viewer_url: string | null
  tried: number
  last_refusal: string
}

/** Sign in inside a browser window the server opens (shown here through noVNC); the app keeps the session it sees. */
function BrowserLoginForm({ options, status, onSaved }: { options: AuthOptions; status: ConnectionStatus; onSaved: (s: ConnectionStatus) => void }) {
  const [login, setLogin] = useState<BrowserLoginStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const timer = useRef<number | null>(null)
  const base = `/api/connections/${status.product}/browser-login`
  const active = login?.state === 'starting' || login?.state === 'waiting'

  const stopPolling = () => {
    if (timer.current !== null) window.clearInterval(timer.current)
    timer.current = null
  }

  const poll = useCallback(() => {
    stopPolling()
    timer.current = window.setInterval(() => {
      void api<BrowserLoginStatus>(base)
        .then(async (found) => {
          setLogin(found)
          if (found.state === 'starting' || found.state === 'waiting') return
          stopPolling()
          if (found.state === 'connected') onSaved(await api<ConnectionStatus>(`/api/connections/${status.product}`))
        })
        .catch((e: unknown) => setError(errorText(e)))
    }, 1500)
  }, [base, onSaved, status.product])

  useEffect(() => {
    // a window may already be open (page reloaded): show it again
    void api<BrowserLoginStatus>(base)
      .then((found) => {
        if (found.state === 'starting' || found.state === 'waiting') {
          setLogin(found)
          poll()
        }
      })
      .catch((e: unknown) => setError(errorText(e)))
    return stopPolling
  }, [base, poll])

  async function start() {
    if (!options.browser.login_url) return
    setError(null)
    try {
      setLogin(await api<BrowserLoginStatus>(base, { method: 'POST', body: JSON.stringify({ login_url: options.browser.login_url, product_url: options.product_url }) }))
      poll()
    } catch (e) {
      setError(errorText(e))
    }
  }

  async function cancel() {
    stopPolling()
    try {
      setLogin(await api<BrowserLoginStatus>(base, { method: 'DELETE' }))
    } catch (e) {
      setError(errorText(e))
    }
  }

  if (!options.browser.login_url) return null
  return (
    <div className="stack">
      <div className="row">
        {active ? (
          <button type="button" className="btn" onClick={() => void cancel()}>
            Cancel
          </button>
        ) : (
          <button type="button" className="btn primary" onClick={() => void start()}>
            <AppWindow size={16} /> Sign in in a window
          </button>
        )}
        <span className="muted small">
          {!login || login.state === 'idle'
            ? 'Opens the login page here. Sign in as usual; the app keeps the session by itself.'
            : login.state === 'waiting'
              ? 'Sign in in the window that opened over this page.'
              : `${login.state}: ${login.detail}`}
        </span>
      </div>
      {login?.state === 'waiting' && login.viewer_url && (
        <>
          <div className="scrim" />
          <div className="login-modal" role="dialog" aria-modal="true" aria-label="Sign-in window">
            <div className="login-modal-head">
              <div className="grow stack tight">
                <h2>Sign in to {status.product}</h2>
                <span className="muted small">
                  The app checks the requests this window sends ({login.tried} so far) and closes it once one proves the session.
                </span>
                {login.last_refusal && <span className="muted small wrap-any">Last request not accepted: {login.last_refusal}</span>}
              </div>
              <button type="button" className="btn" onClick={() => void cancel()}>
                Cancel
              </button>
            </div>
            <iframe title="Sign-in window" src={login.viewer_url} className="login-modal-screen" />
          </div>
        </>
      )}
      {login?.state === 'failed' && <Alert tone="danger">{login.detail}</Alert>}
      <ErrorAlert error={error} />
    </div>
  )
}

function SessionForm({ options, status, onSaved }: { options: AuthOptions; status: ConnectionStatus; onSaved: (s: ConnectionStatus) => void }) {
  const [curl, setCurl] = useState('')
  const [hours, setHours] = useState(8)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      onSaved(await api<ConnectionStatus>(`/api/connections/${status.product}/session`, { method: 'PUT', body: JSON.stringify({ curl, hours, product_url: options.product_url }) }))
      setCurl('')
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="stack">
      <details className="box">
        <summary>How to copy a signed-in request</summary>
        <ol className="small" style={{ margin: 0, paddingLeft: 18 }}>
          {options.browser.steps.map((step, i) =>
            i === 0 && options.browser.login_url ? (
              <li key={step}>
                Open the{' '}
                <a href={options.browser.login_url} target="_blank" rel="noreferrer">
                  login page
                </a>{' '}
                and sign in with your own account.
              </li>
            ) : (
              <li key={step}>{step}</li>
            ),
          )}
        </ol>
      </details>
      <label className="field">
        Copied request (cURL)
        <textarea rows={4} value={curl} onChange={(e) => setCurl(e.target.value)} placeholder="curl 'https://app.example.com/api/...' -H ... -b ..." spellCheck={false} autoComplete="off" />
        <span className="hint">Only cookies and auth headers are kept, encrypted. The text is cleared after saving.</span>
      </label>
      <div className="row">
        <label className="check">
          Forget after
          <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
            {[1, 8, 24].map((h) => (
              <option key={h} value={h}>
                {h} h
              </option>
            ))}
          </select>
        </label>
        <button type="submit" className="btn primary" disabled={busy || !curl.trim()}>
          {busy ? 'Testing…' : 'Test and save'}
        </button>
      </div>
      <ErrorAlert error={error} />
      <details className="box">
        <summary>Technical details</summary>
        <p className="small muted">
          The app sends the same GET request again with the cookies and headers, and once without them. It accepts the session only if
          the request returns data with them and fails without them. No clicks in the product are automated.
        </p>
      </details>
    </form>
  )
}

function LoginMethods({ options }: { options: AuthOptions }) {
  return (
    <Panel title="Login methods found" icon={<ShieldCheck size={16} />}>
      <ul className="methods">
        {options.api.map((o) => (
          <li key={o.id}>
            <strong>{o.kind === 'apiKey' ? 'API key' : o.name || o.id}</strong>{' '}
            <span className="muted small">
              public API ·{' '}
              {o.kind === 'apiKey' ? (
                <>
                  sent in {o.location} <code>{o.name}</code>
                </>
              ) : (
                `${o.kind} ${o.location}`
              )}
            </span>{' '}
            {o.kind === 'apiKey' ? <Badge tone="success">Supported</Badge> : <Badge>Found, not supported yet</Badge>}
          </li>
        ))}
        <li>
          <strong>Browser session</strong>{' '}
          <span className="muted small">
            web app API{options.browser.login_url ? ` · sign in at ${options.browser.login_url}` : ''} in a window here, or paste one request as cURL
          </span>{' '}
          <Badge tone="success">Supported</Badge>
        </li>
      </ul>
      {!options.catalog_found && (
        <p className="muted small">
          API login methods come from the product&apos;s API spec: run a public discovery in <a href="#/discovery">Discovery</a> to see them. The browser session works now.
        </p>
      )}
    </Panel>
  )
}

function ConnectionPanels({ options, status, setStatus, busy }: { options: AuthOptions; status: ConnectionStatus; setStatus: (s: ConnectionStatus) => void; busy: boolean }) {
  const key = status.api_key
  const session = status.session
  const apiKeyOptions = options.api.filter((o) => o.kind === 'apiKey')
  let apiBody: ReactNode
  if (!options.catalog_found)
    apiBody = (
      <Alert>
        API login methods come from the product&apos;s API spec. Run a public discovery in <a href="#/discovery">Discovery</a> to see them.
      </Alert>
    )
  else if (options.api.length === 0) apiBody = <Alert>The product&apos;s API spec lists no login method.</Alert>
  else
    apiBody = (
      <>
        {apiKeyOptions.map((option) => (
          <ApiKeyForm key={option.id} option={option} status={status} onSaved={setStatus} />
        ))}
      </>
    )

  return (
    <div className="grid cols-2">
      <Panel title="API key" icon={<KeyRound size={16} />} actions={<StateBadge connected={!!key} ok={key?.test.ok ?? false} />}>
        {key && (
          <dl className="kv">
            <dt>Key</dt>
            <dd>
              <code>{key.hint}</code> <span className="muted small">masked · from {key.source}</span>
            </dd>
            <Validation test={key.test} />
          </dl>
        )}
        {!busy && apiBody}
      </Panel>
      <Panel
        title="Browser session"
        icon={<Cookie size={16} />}
        actions={<StateBadge connected={!!session} expired={session?.expired} ok={session?.test.ok ?? false} />}
      >
        {session && (
          <dl className="kv">
            <dt>Expires</dt>
            <dd className={session.expired ? 'warn' : ''}>
              {when(session.expires_at)} {session.expired && '(connect again)'}
            </dd>
            <dt>Stored</dt>
            <dd>
              {session.cookie_names.length} cookies, {session.header_names.length} auth headers <span className="muted small">· values never shown</span>
            </dd>
            <Validation test={session.test} />
          </dl>
        )}
        {/* no catalog needed: the product's domain comes from the URL above */}
        <BrowserLoginForm options={options} status={status} onSaved={setStatus} />
        <details className="box">
          <summary>Or paste a signed-in request (cURL)</summary>
          <SessionForm options={options} status={status} onSaved={setStatus} />
        </details>
      </Panel>
    </div>
  )
}

async function fetchConnection(url: string): Promise<[AuthOptions, ConnectionStatus]> {
  const found = await api<AuthOptions>(`/api/connections/options?product_url=${encodeURIComponent(url)}`)
  return [found, await api<ConnectionStatus>(`/api/connections/${found.product}`)]
}

export default function Connections({ ws }: { ws: Workspace }) {
  const known = ws.version?.meta.product_url ?? ''
  const [typed, setProductUrl] = useState<string | null>(null)
  const productUrl = typed ?? known
  const [options, setOptions] = useState<AuthOptions | null>(null)
  const [status, setStatusState] = useState<ConnectionStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { refresh } = ws

  const setStatus = useCallback(
    (next: ConnectionStatus) => {
      setStatusState(next)
      refresh() // the header shows the connection too
    },
    [refresh],
  )

  async function load(url: string) {
    if (!url.trim()) return
    setBusy(true)
    setError(null)
    try {
      const [found, current] = await fetchConnection(url)
      setOptions(found)
      setStatusState(current)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (!known) return
    let stop = false
    fetchConnection(known)
      .then(([found, current]) => {
        if (stop) return
        setOptions(found)
        setStatusState(current)
      })
      .catch((e: unknown) => !stop && setError(errorText(e)))
    return () => {
      stop = true
    }
  }, [known])

  async function run(action: () => Promise<ConnectionStatus>) {
    setBusy(true)
    setError(null)
    try {
      setStatus(await action())
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  const product = options?.product ?? ''
  const connected = !!(status?.api_key || status?.session)
  const retest = () => run(() => api<ConnectionStatus>(`/api/connections/${product}/test`, { method: 'POST' }))
  const disconnect = () => {
    if (!window.confirm('Delete the saved API key and browser session for this product?')) return
    void run(async () => {
      await api<void>(`/api/connections/${product}`, { method: 'DELETE' })
      return api<ConnectionStatus>(`/api/connections/${product}`)
    })
  }

  return (
    <>
      <PageHead
        title="Connections"
        text="Connect your own account. Secrets are stored encrypted on the server, never in the catalog, logs or evidence; this page shows masked hints only."
        actions={
          connected && (
            <>
              <button type="button" className="btn" onClick={() => void retest()} disabled={busy}>
                <RefreshCw size={16} className={busy ? 'spin' : ''} /> Test connections
              </button>
              <button type="button" className="btn danger" onClick={disconnect} disabled={busy}>
                <Trash size={16} /> Disconnect all
              </button>
            </>
          )
        }
      />
      <div className="stack">
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault()
            void load(productUrl)
          }}
        >
          <input className="grow" value={productUrl} onChange={(e) => setProductUrl(e.target.value)} placeholder="https://www.example.com" aria-label="Product URL" style={{ maxWidth: 480 }} />
          <button type="submit" className="btn" disabled={busy || !productUrl.trim()}>
            Show login methods
          </button>
        </form>
        <ErrorAlert error={error} />
        {!options && !error && (busy || known) && <Loading text="Looking for login methods…" />}
        {options && <LoginMethods options={options} />}
        {options && status && <ConnectionPanels options={options} status={status} setStatus={setStatus} busy={busy && !status} />}
      </div>
    </>
  )
}
