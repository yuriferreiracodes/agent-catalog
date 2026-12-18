import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'

type ApiAuthOption = { id: string; kind: string; location: string; name: string; description: string; docs_url: string | null }
type AuthOptions = {
  product: string
  product_url: string
  catalog_found: boolean
  api: ApiAuthOption[]
  browser: { login_url: string | null; steps: string[] }
}
type CheckInfo = { ok: boolean; status_code: number | null; detail: string; target: string; tested_at: string }
type ConnectionStatus = {
  product: string
  api_key: { method_id: string; hint: string; source: string; test: CheckInfo } | null
  session: { cookie_names: string[]; header_names: string[]; expires_at: string; expired: boolean; test: CheckInfo } | null
  env_api_key_available: boolean
}

function Check({ test }: { test: CheckInfo }) {
  return (
    <span className={test.ok ? 'good' : 'bad'}>
      {test.ok ? 'working' : `failed: ${test.detail}`} <span className="muted">({test.target}, {new Date(test.tested_at).toLocaleString()})</span>
    </span>
  )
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
      <label>
        API key (sent as {option.location} <code>{option.name}</code>)
        <input type="password" autoComplete="off" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Paste your API key" />
      </label>
      <div className="row">
        <button type="submit" disabled={busy || !key.trim()}>Test and save</button>
        {status.env_api_key_available && (
          <button type="button" disabled={busy} onClick={() => void save(true)}>Use the key from the server environment</button>
        )}
        {option.docs_url && <a href={option.docs_url} target="_blank" rel="noreferrer">How to get a key</a>}
      </div>
      {busy && <p className="muted">Testing with a read-only call…</p>}
      {error && <p className="bad">{error}</p>}
    </form>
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
      onSaved(await api<ConnectionStatus>(`/api/connections/${status.product}/session`, { method: 'PUT', body: JSON.stringify({ curl, hours }) }))
      setCurl('')
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="stack">
      <ol>
        {options.browser.steps.map((step, i) =>
          i === 0 && options.browser.login_url ? (
            <li key={step}>
              Open the <a href={options.browser.login_url} target="_blank" rel="noreferrer">login page</a> and sign in with your own account.
            </li>
          ) : (
            <li key={step}>{step}</li>
          ),
        )}
      </ol>
      <label>
        Copied request (cURL)
        <textarea rows={5} value={curl} onChange={(e) => setCurl(e.target.value)} placeholder="curl 'https://app.example.com/api/...' -H ... -b ..." spellCheck={false} />
      </label>
      <div className="row">
        <label className="inline">
          Forget the session after
          <select value={hours} onChange={(e) => setHours(Number(e.target.value))}>
            {[1, 8, 24].map((h) => <option key={h} value={h}>{h} h</option>)}
          </select>
        </label>
        <button type="submit" disabled={busy || !curl.trim()}>Test and save</button>
      </div>
      {busy && <p className="muted">Sending the same GET request again…</p>}
      {error && <p className="bad">{error}</p>}
    </form>
  )
}

export default function Connect() {
  const [productUrl, setProductUrl] = useState('https://www.brevo.com')
  const [options, setOptions] = useState<AuthOptions | null>(null)
  const [status, setStatus] = useState<ConnectionStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function load(e?: FormEvent) {
    e?.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const found = await api<AuthOptions>(`/api/connections/options?product_url=${encodeURIComponent(productUrl)}`)
      setOptions(found)
      setStatus(await api<ConnectionStatus>(`/api/connections/${found.product}`))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  async function run(action: () => Promise<ConnectionStatus | undefined>) {
    setBusy(true)
    setError(null)
    try {
      const next = await action()
      if (next) setStatus(next)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  const product = options?.product ?? ''
  const retest = () => run(() => api<ConnectionStatus>(`/api/connections/${product}/test`, { method: 'POST' }))
  const disconnect = () =>
    run(async () => {
      await api<void>(`/api/connections/${product}`, { method: 'DELETE' })
      return api<ConnectionStatus>(`/api/connections/${product}`)
    })

  return (
    <section className="card">
      <h2>Connect your account</h2>
      <form onSubmit={(e) => void load(e)} className="row">
        <input value={productUrl} onChange={(e) => setProductUrl(e.target.value)} aria-label="Product URL" />
        <button type="submit" disabled={busy}>Show login methods</button>
      </form>
      {error && <p className="bad">{error}</p>}

      {options && status && (
        <>
          <h3>Status for {options.product}</h3>
          <ul>
            <li>
              API key:{' '}
              {status.api_key ? (
                <>
                  <code>{status.api_key.hint}</code> ({status.api_key.source}) — <Check test={status.api_key.test} />
                </>
              ) : (
                'not connected'
              )}
            </li>
            <li>
              Browser session:{' '}
              {status.session ? (
                status.session.expired ? (
                  <span className="bad">expired, connect again</span>
                ) : (
                  <>
                    cookies {status.session.cookie_names.join(', ')}, until {new Date(status.session.expires_at).toLocaleString()} —{' '}
                    <Check test={status.session.test} />
                  </>
                )
              ) : (
                'not connected'
              )}
            </li>
          </ul>
          {(status.api_key || status.session) && (
            <div className="row">
              <button onClick={() => void retest()} disabled={busy}>Test again</button>
              <button onClick={() => void disconnect()} disabled={busy}>Disconnect (delete secrets)</button>
            </div>
          )}

          <h3>Option 1: API key</h3>
          {!options.catalog_found && <p className="muted">No catalog for this product yet: run discovery first to see its API login methods.</p>}
          {options.catalog_found && options.api.length === 0 && <p className="muted">The product's API spec lists no login method.</p>}
          {options.api.map((option) =>
            option.kind === 'apiKey' ? (
              <ApiKeyForm key={option.id} option={option} status={status} onSaved={setStatus} />
            ) : (
              <p key={option.id} className="muted">
                {option.id} ({option.kind}{option.name ? ` ${option.name}` : ''}): found in the spec, not supported yet.
              </p>
            ),
          )}

          <h3>Option 2: browser login</h3>
          {options.catalog_found ? (
            <SessionForm options={options} status={status} onSaved={setStatus} />
          ) : (
            <p className="muted">Run discovery first.</p>
          )}
          <p className="muted">Secrets are stored encrypted on the server, never in the catalog, logs or evidence. Only masked hints are shown here.</p>
        </>
      )}
    </section>
  )
}
