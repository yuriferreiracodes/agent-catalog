import { useCallback, useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { FunnelX, Library, Play, Search } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import { ReplayById, ReplayCard } from './ReplayView'
import type { Action, ActionSummary, ReplayRecord, Visibility } from './types'
import { Alert, Badge, Drawer, Empty, ErrorAlert, Json, Loading, MethodBadge, PageHead, Pager, Panel, ReplayBadge, VisibilityBadge } from './ui'
import { when } from './format'

type Inputs = { schema: Record<string, unknown>; example: Record<string, unknown>; requires_confirmation: boolean; routes: string[] }
type Filter = 'all' | Visibility

const FILTERS: { id: Filter; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'public', label: 'Public' },
  { id: 'private', label: 'Private' },
  { id: 'both', label: 'Both' },
]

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
      setError('The inputs are not valid JSON.')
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

  if (!inputs) return error ? <ErrorAlert error={error} /> : <Loading text="Loading inputs…" />
  return (
    <form onSubmit={(e) => void run(e)} className="stack">
      <p className="small muted">
        Runs over HTTP with your connected account, never by clicking in the product. Inputs are grouped by where they go: <code>path</code>,{' '}
        <code>query</code>, <code>header</code>, <code>body</code>. Required fields are prefilled.
      </p>
      <textarea rows={Math.min(14, text.split('\n').length + 1)} value={text} onChange={(e) => setText(e.target.value)} aria-label="Inputs (JSON)" spellCheck={false} />
      <Json value={inputs.schema} label="Input schema" />
      <div className="row">
        {inputs.routes.length > 0 && (
          <label className="check">
            Route
            <select value={route} onChange={(e) => setRoute(e.target.value)}>
              <option value="">Auto (API key if connected)</option>
              <option value="public">Public API</option>
              <option value="private">Web app session</option>
            </select>
          </label>
        )}
      </div>
      {inputs.requires_confirmation && (
        <Alert tone="warning">
          <label className="check">
            <input type="checkbox" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
            <strong>This changes data in my account. Run it.</strong>
          </label>
        </Alert>
      )}
      <div className="row">
        <button type="submit" className="btn primary" disabled={busy || (inputs.requires_confirmation && !confirm)}>
          <Play size={16} /> {busy ? 'Running…' : 'Run action'}
        </button>
      </div>
      <ErrorAlert error={error} />
      {record && !record.sent && <Alert tone="danger">Not sent: {record.message}</Alert>}
      {record && record.sent && <ReplayCard record={record} />}
    </form>
  )
}

function ActionDrawer({ product, id, onClose }: { product: string; id: string; onClose: () => void }) {
  const [action, setAction] = useState<Action | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api<Action>(`/api/catalogs/${product}/actions/${id}`)
      .then(setAction)
      .catch((e: unknown) => setError(errorText(e)))
  }, [product, id])

  const privateEndpoint = action?.replay_hints.private_endpoint as { base_url: string; path: string } | undefined
  const lastReplay = action?.replay.evidence?.split('/').pop()?.replace(/\.json$/, '')
  const captures = action?.sources.filter((s) => s.kind !== 'openapi') ?? []
  const specs = action?.sources.filter((s) => s.kind === 'openapi') ?? []

  return (
    <Drawer
      title={action?.name ?? id}
      onClose={onClose}
      head={
        action && (
          <div className="row">
            <VisibilityBadge value={action.visibility} />
            <Badge>{action.effect}</Badge>
            <ReplayBadge status={action.replay.status} />
            <code className="muted small">{action.id}</code>
          </div>
        )
      }
    >
      {error && <ErrorAlert error={error} />}
      {!action && !error && <Loading />}
      {action && (
        <>
          <section>
            <div className="section-title">Call</div>
            <div className="stack tight">
              <div className="endpoint wrap-any">
                <MethodBadge method={action.method} />
                <span>
                  {action.base_url}
                  {action.path}
                </span>
              </div>
              {privateEndpoint && (
                <div className="small muted wrap-any">
                  The web app does the same with{' '}
                  <code>
                    {privateEndpoint.base_url}
                    {privateEndpoint.path}
                  </code>
                </div>
              )}
            </div>
          </section>
          {action.description && (
            <section>
              <div className="section-title">Description</div>
              <p className="wrap-any" style={{ whiteSpace: 'pre-wrap', maxHeight: '12rem', overflow: 'auto' }}>
                {action.description}
              </p>
            </section>
          )}
          <section>
            <div className="section-title">Authentication and sources</div>
            <dl className="kv">
              <dt>Category</dt>
              <dd>{action.category}</dd>
              <dt>Auth</dt>
              <dd>{action.auth.join(', ') || 'none'}</dd>
              {specs.length > 0 && (
                <>
                  <dt>OpenAPI</dt>
                  <dd className="wrap-any small">
                    {specs.map((s) => s.operation_id ?? s.ref).join(', ')}
                  </dd>
                </>
              )}
              <dt>Capture evidence</dt>
              <dd className="wrap-any small">{captures.length ? captures.map((s) => s.ref).join(', ') : <span className="muted">none (documented API only)</span>}</dd>
            </dl>
          </section>
          {action.parameters.length > 0 && (
            <section>
              <div className="section-title">Parameters</div>
              <div className="panel table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Name</th>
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
                        <td className="muted">{p.in}</td>
                        <td className="muted">{String(p.schema.type ?? '')}</td>
                        <td className="muted small">{p.description.slice(0, 160)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
          {(action.request_body || Object.keys(action.responses).length > 0) && (
            <section className="stack tight">
              <div className="section-title">Schemas</div>
              {action.request_body && <Json value={action.request_body.content} label={`Request body (${action.request_body.content_type})`} />}
              {Object.keys(action.responses).length > 0 && <Json value={action.responses} label={`Responses: ${Object.keys(action.responses).join(', ')}`} />}
            </section>
          )}
          <section>
            <div className="section-title">Last run {action.replay.verified_at && <span>· {when(action.replay.verified_at)}</span>}</div>
            {lastReplay ? <ReplayById product={product} id={lastReplay} /> : <p className="muted">Never ran with a real account.</p>}
          </section>
          <section>
            <div className="section-title">Run this action</div>
            <RunForm product={product} action={action} />
          </section>
        </>
      )}
    </Drawer>
  )
}

export default function Catalog({ ws }: { ws: Workspace }) {
  const product = ws.version?.product ?? null
  const [actions, setActions] = useState<ActionSummary[] | null>(null)
  const [filter, setFilter] = useState<Filter>('all')
  const [category, setCategory] = useState('')
  const [effect, setEffect] = useState('')
  const [replay, setReplay] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(0)
  const [size, setSize] = useState(25)
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const close = useCallback(() => setSelected(null), [])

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
  const categories = useMemo(() => [...new Set((actions ?? []).map((a) => a.category))].sort(), [actions])

  const shown = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean)
    return (actions ?? []).filter(
      (a) =>
        (filter === 'all' || a.visibility === filter) &&
        (!category || a.category === category) &&
        (!effect || a.effect === effect) &&
        (!replay || a.replay === replay) &&
        words.every((w) => `${a.id} ${a.name} ${a.method} ${a.path} ${a.category}`.toLowerCase().includes(w)),
    )
  }, [actions, filter, category, effect, replay, query])

  const pages = Math.ceil(shown.length / size)
  const current = Math.min(page, Math.max(pages - 1, 0))
  const rows = shown.slice(current * size, (current + 1) * size)
  const filtered = filter !== 'all' || category || effect || replay || query
  const reset = () => {
    setFilter('all')
    setCategory('')
    setEffect('')
    setReplay('')
    setQuery('')
    setPage(0)
  }
  const set =
    <T,>(fn: (v: T) => void) =>
    (v: T) => {
      fn(v)
      setPage(0)
    }

  if (!ws.loaded) return <Loading />
  if (!product)
    return (
      <Panel>
        <Empty title="No catalog yet" icon={<Library size={28} />}>
          <button type="button" className="btn primary" onClick={() => ws.go('discovery')}>
            Start discovery
          </button>
        </Empty>
      </Panel>
    )

  return (
    <>
      <PageHead title="Action Catalog" text="Every action an agent can run, with its call, schemas, evidence and last real run. Click a row for details." />
      <div className="stack">
        <div className="row between">
          <div className="segmented" role="group" aria-label="Visibility">
            {FILTERS.map((f) => (
              <button key={f.id} type="button" aria-pressed={filter === f.id} onClick={() => set(setFilter)(f.id)}>
                {f.label} <span className="count">{counts[f.id] ?? 0}</span>
              </button>
            ))}
          </div>
          <div className="row">
            <div className="input-icon" style={{ width: 280 }}>
              <Search size={16} />
              <input value={query} onChange={(e) => set(setQuery)(e.target.value)} placeholder="Search name, id, path…" aria-label="Search" />
            </div>
            <select value={category} onChange={(e) => set(setCategory)(e.target.value)} aria-label="Category" style={{ maxWidth: 200 }}>
              <option value="">All categories</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <select value={effect} onChange={(e) => set(setEffect)(e.target.value)} aria-label="Effect">
              <option value="">Any effect</option>
              <option value="read">Read</option>
              <option value="write">Write</option>
              <option value="delete">Delete</option>
            </select>
            <select value={replay} onChange={(e) => set(setReplay)(e.target.value)} aria-label="Replay status">
              <option value="">Any replay status</option>
              <option value="passed">Verified</option>
              <option value="failed">Failed</option>
              <option value="unverified">Unverified</option>
              <option value="not_run">Not run</option>
            </select>
            {filtered && (
              <button type="button" className="btn ghost" onClick={reset}>
                <FunnelX size={16} /> Clear
              </button>
            )}
          </div>
        </div>
        <ErrorAlert error={error} />
        <Panel flush>
          {!actions ? (
            <Loading />
          ) : shown.length === 0 ? (
            <Empty title="No action matches the filters">
              <button type="button" className="btn" onClick={reset}>
                Clear filters
              </button>
            </Empty>
          ) : (
            <>
              <div className="table-wrap">
                <table className="data clickable">
                  <thead>
                    <tr>
                      <th>Action</th>
                      <th>Endpoint</th>
                      <th>Category</th>
                      <th>Visibility</th>
                      <th>Effect</th>
                      <th>Verification</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((a) => (
                      <tr
                        key={a.id}
                        onClick={() => setSelected(a.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            setSelected(a.id)
                          }
                        }}
                        tabIndex={0}
                        className={selected === a.id ? 'selected' : ''}
                        aria-label={`Open ${a.name}`}
                      >
                        <td className="name">
                          <strong title={a.name}>{a.name}</strong>
                          <code className="muted small id" title={a.id}>
                            {a.id}
                          </code>
                        </td>
                        <td className="ep">
                          <div className="endpoint" title={`${a.method} ${a.path}`}>
                            <MethodBadge method={a.method} />
                            <span className="path">{a.path}</span>
                          </div>
                        </td>
                        <td className="muted small">{a.category}</td>
                        <td>
                          <VisibilityBadge value={a.visibility} />
                        </td>
                        <td className="muted">{a.effect}</td>
                        <td>
                          <ReplayBadge status={a.replay} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pager page={current} pages={pages} total={shown.length} size={size} onPage={setPage} onSize={set(setSize)} />
            </>
          )}
        </Panel>
      </div>
      {selected && <ActionDrawer key={selected} product={product} id={selected} onClose={close} />}
    </>
  )
}
