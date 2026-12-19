import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'
import { ReplayById, ReplayCard } from './ReplayView'
import type { Action, ActionSummary, ReplayRecord, Visibility } from './types'

type Inputs = { schema: Record<string, unknown>; example: Record<string, unknown>; requires_confirmation: boolean; routes: string[] }
type Filter = 'all' | Visibility

const FILTERS: { id: Filter; label: string; help: string }[] = [
  { id: 'all', label: 'All', help: '' },
  { id: 'public', label: 'Public', help: 'in the documented API only' },
  { id: 'private', label: 'Private', help: 'only in the signed-in web app' },
  { id: 'both', label: 'Both', help: 'in the API and seen in the web app' },
]

const replayClass = (status: string) => (status === 'passed' ? 'good' : status === 'failed' ? 'bad' : 'muted')

function RunForm({ product, action }: { product: string; action: Action }) {
  const [inputs, setInputs] = useState<Inputs | null>(null)
  const [text, setText] = useState('{}')
  const [route, setRoute] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [record, setRecord] = useState<ReplayRecord | null>(null)

  useEffect(() => {
    api<Inputs>(`/api/catalogs/${product}/actions/${action.id}/inputs`)
      .then((found) => {
        setInputs(found)
        setText(JSON.stringify(found.example, null, 2))
      })
      .catch((e: unknown) => setError(errorText(e)))
  }, [product, action.id])

  async function run(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setRecord(null)
    let parsed: unknown
    try {
      parsed = JSON.parse(text)
    } catch {
      setError('the inputs are not valid JSON')
      return
    }
    setBusy(true)
    try {
      const body = { inputs: parsed, confirm, route: route || null }
      setRecord(await api<ReplayRecord>(`/api/catalogs/${product}/actions/${action.id}/run`, { method: 'POST', body: JSON.stringify(body) }))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  if (!inputs) return error ? <p className="bad">{error}</p> : <p className="muted">Loading inputs…</p>
  return (
    <form onSubmit={(e) => void run(e)} className="stack">
      <p className="muted">
        Runs over HTTP with your connected account (API key or session), never by clicking in the product. Inputs are grouped
        by where they go: <code>path</code>, <code>query</code>, <code>header</code>, <code>body</code>.
      </p>
      <textarea rows={Math.min(14, text.split('\n').length + 1)} value={text} onChange={(e) => setText(e.target.value)} aria-label="Inputs" />
      <details>
        <summary className="muted">Input schema</summary>
        <pre>{JSON.stringify(inputs.schema, null, 2)}</pre>
      </details>
      <div className="row">
        {inputs.routes.length > 0 && (
          <label>
            Route
            <select value={route} onChange={(e) => setRoute(e.target.value)}>
              <option value="">auto (API key if connected)</option>
              <option value="public">public API</option>
              <option value="private">web app (session)</option>
            </select>
          </label>
        )}
        {inputs.requires_confirmation && (
          <label className="inline">
            <input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            <strong>This changes data in my account: run it</strong>
          </label>
        )}
        <button type="submit" disabled={busy || (inputs.requires_confirmation && !confirm)}>
          {busy ? 'Running…' : 'Run'}
        </button>
      </div>
      {error && <p className="bad">{error}</p>}
      {record && !record.sent && <p className="bad">Not sent: {record.message}</p>}
      {record && record.sent && <ReplayCard record={record} />}
    </form>
  )
}

function ActionDetail({ product, id, onClose }: { product: string; id: string; onClose: () => void }) {
  const [action, setAction] = useState<Action | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api<Action>(`/api/catalogs/${product}/actions/${id}`)
      .then(setAction)
      .catch((e: unknown) => setError(errorText(e)))
  }, [product, id])

  if (error) return <p className="bad">{error}</p>
  if (!action) return <p className="muted">Loading…</p>
  const privateEndpoint = action.replay_hints.private_endpoint as { base_url: string; path: string } | undefined
  const lastReplay = action.replay.evidence?.split('/').pop()?.replace(/\.json$/, '')
  return (
    <div className="detail stack">
      <div className="row">
        <h3 style={{ margin: 0 }}>{action.name}</h3>
        <span className={`tag ${action.visibility}`}>{action.visibility}</span>
        <span className="muted">{action.effect}</span>
        <button type="button" onClick={onClose} style={{ marginLeft: 'auto' }}>
          Close
        </button>
      </div>
      <code>
        {action.method} {action.base_url}
        {action.path}
      </code>
      {privateEndpoint && (
        <span className="muted">
          The web app does the same with{' '}
          <code>
            {privateEndpoint.base_url}
            {privateEndpoint.path}
          </code>
        </span>
      )}
      <span className="muted">
        id <code>{action.id}</code> · category {action.category} · auth {action.auth.join(', ') || 'none'} · source{' '}
        {action.sources.map((s) => (s.kind === 'openapi' ? 'OpenAPI spec' : `capture ${s.ref}`)).join(' + ')}
      </span>
      {action.description && <p className="description">{action.description}</p>}
      {action.parameters.length > 0 && (
        <table className="actions">
          <thead>
            <tr>
              <th>Parameter</th>
              <th>In</th>
              <th>Type</th>
              <th>Description</th>
            </tr>
          </thead>
          <tbody>
            {action.parameters.map((p) => (
              <tr key={`${p.in}-${p.name}`}>
                <td>
                  <code>{p.name}</code>
                  {p.required && <span className="bad"> *</span>}
                </td>
                <td>{p.in}</td>
                <td>{String(p.schema.type ?? '')}</td>
                <td className="muted">{p.description.slice(0, 160)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {action.request_body && (
        <details>
          <summary>Request body ({action.request_body.content_type})</summary>
          <pre>{JSON.stringify(action.request_body.content, null, 2)}</pre>
        </details>
      )}
      {Object.keys(action.responses).length > 0 && (
        <details>
          <summary>Responses: {Object.keys(action.responses).join(', ')}</summary>
          <pre>{JSON.stringify(action.responses, null, 2)}</pre>
        </details>
      )}
      <h3>
        Last run: <span className={replayClass(action.replay.status)}>{action.replay.status.replace('_', ' ')}</span>
      </h3>
      {lastReplay && <ReplayById product={product} id={lastReplay} />}
      <h3>Run this action</h3>
      <RunForm product={product} action={action} />
    </div>
  )
}

export default function Catalog({ product }: { product: string | null }) {
  const [actions, setActions] = useState<ActionSummary[] | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [effect, setEffect] = useState('')
  const [replay, setReplay] = useState('')
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!product) return
    api<ActionSummary[]>(`/api/catalogs/${product}/actions?limit=500`)
      .then(setActions)
      .catch((e: unknown) => setError(errorText(e)))
  }, [product])

  const counts = useMemo(() => {
    const found: Record<string, number> = { all: actions?.length ?? 0 }
    for (const a of actions ?? []) found[a.visibility] = (found[a.visibility] ?? 0) + 1
    return found
  }, [actions])

  const shown = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean)
    return (actions ?? []).filter(
      (a) =>
        (filter === 'all' || a.visibility === filter) &&
        (!effect || a.effect === effect) &&
        (!replay || a.replay === replay) &&
        words.every((w) => `${a.id} ${a.name} ${a.path} ${a.category}`.toLowerCase().includes(w)),
    )
  }, [actions, filter, effect, replay, query])

  if (!product) return <section className="card muted">No catalog yet: run a discovery first.</section>
  return (
    <section className="card">
      <h2>Catalog: {product}</h2>
      <div className="row" role="group" aria-label="Visibility">
        {FILTERS.map((f) => (
          <button
            key={f.id}
            type="button"
            className={filter === f.id ? 'chip active' : 'chip'}
            onClick={() => setFilter(f.id)}
            title={f.help}
            aria-pressed={filter === f.id}
          >
            {f.label} {counts[f.id] ?? 0}
          </button>
        ))}
      </div>
      <div className="row">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search: contact, list, POST /contacts…" aria-label="Search" />
        <select value={effect} onChange={(e) => setEffect(e.target.value)} aria-label="Effect">
          <option value="">any effect</option>
          <option value="read">read</option>
          <option value="write">write</option>
          <option value="delete">delete</option>
        </select>
        <select value={replay} onChange={(e) => setReplay(e.target.value)} aria-label="Last run">
          <option value="">any last run</option>
          <option value="passed">passed</option>
          <option value="failed">failed</option>
          <option value="unverified">unverified</option>
          <option value="not_run">not run</option>
        </select>
      </div>
      {error && <p className="bad">{error}</p>}
      {selected && <ActionDetail key={selected} product={product} id={selected} onClose={() => setSelected(null)} />}
      {!actions ? (
        <p className="muted">Loading…</p>
      ) : (
        <>
          <p className="muted">
            {shown.length} of {actions.length} actions. Click one to see its schemas and run it.
          </p>
          <table className="actions clickable">
            <thead>
              <tr>
                <th>Action</th>
                <th>Label</th>
                <th>Call</th>
                <th>Effect</th>
                <th>Last run</th>
              </tr>
            </thead>
            <tbody>
              {shown.slice(0, 200).map((a) => (
                <tr key={a.id} onClick={() => setSelected(a.id)} className={selected === a.id ? 'selected' : ''}>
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
                  <td className={replayClass(a.replay)}>{a.replay.replace('_', ' ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {shown.length > 200 && <p className="muted">Showing the first 200: search or filter to see more.</p>}
        </>
      )}
    </section>
  )
}
