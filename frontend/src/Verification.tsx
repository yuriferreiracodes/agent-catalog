import { useCallback, useEffect, useMemo, useState } from 'react'
import { Bot, FileSearch, RefreshCw, ShieldCheck } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import { ago, routeLabel, when } from './format'
import { ReplayCard } from './ReplayView'
import type { ActionSummary, ReplayRecord, VerificationDetail } from './types'
import { Alert, Badge, Drawer, Empty, ErrorAlert, Loading, PageHead, Panel, ReplayBadge, VisibilityBadge } from './ui'

function Metric({ label, value, sub, tone }: { label: string; value: string | number; sub?: string; tone?: string }) {
  return (
    <div className="panel metric">
      <span className="label">{label}</span>
      <span className={`value ${tone ?? ''}`}>{value}</span>
      {sub && <span className="sub">{sub}</span>}
    </div>
  )
}

function Coverage({ report, current }: { report: VerificationDetail; current: number }) {
  const s = report.summary
  const cats = Object.entries(report.by_category).sort((a, b) => b[1].official - a[1].official)
  return (
    <>
      <div className="grid cols-4">
        <Metric label="Coverage" value={`${s.coverage_percent}%`} tone={s.coverage_percent === 100 ? 'good' : 'warn'} sub={`${s.exact}/${s.official_operations} official operations exact`} />
        <Metric label="Schema mismatches" value={s.mismatches} tone={s.mismatches ? 'bad' : 'good'} sub="parameters, request and response schemas" />
        <Metric label="Missing / extra" value={`${s.missing} / ${s.extra}`} tone={s.missing + s.extra ? 'bad' : 'good'} sub="operations not in the catalog / not in the spec" />
        <Metric label="Duplicates" value={s.duplicate_errors} tone={s.duplicate_errors ? 'bad' : 'good'} sub="same id, or same method and path" />
      </div>
      <Alert tone={report.ok ? 'success' : 'danger'}>
        <strong>{report.ok ? 'PASS' : 'FAIL'}</strong> · catalog version {report.version} · {when(report.created_at)} · {report.sources.length} official spec files
        downloaded again by an independent verifier
        {report.version !== current && <span> · made for an older version: verify again</span>}
      </Alert>
      <div className="grid main-side">
        <Panel title="Coverage by category" flush>
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Category</th>
                  <th className="num">Official</th>
                  <th className="num">Exact</th>
                  <th className="num">Missing</th>
                  <th>Coverage</th>
                </tr>
              </thead>
              <tbody>
                {cats.map(([name, c]) => (
                  <tr key={name}>
                    <td>{name}</td>
                    <td className="num">{c.official}</td>
                    <td className="num">{c.exact}</td>
                    <td className={`num ${c.missing ? 'bad' : ''}`}>{c.missing}</td>
                    <td>
                      <div className="row" style={{ flexWrap: 'nowrap' }}>
                        <div className="meter grow">
                          <span style={{ width: `${c.coverage_percent}%`, background: c.coverage_percent === 100 ? undefined : 'var(--warning)' }} />
                        </div>
                        <span className="small muted" style={{ width: 44, textAlign: 'right' }}>
                          {c.coverage_percent}%
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
        <div className="stack">
          <Panel title="What was compared">
            {Object.keys(report.checked ?? {}).length ? (
              <dl className="kv small">
                {Object.entries(report.checked).map(([what, n]) => (
                  <div key={what} style={{ display: 'contents' }}>
                    <dt>{what.replaceAll('_', ' ')}</dt>
                    <dd>{n}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <span className="muted small">No detail saved for this report.</span>
            )}
          </Panel>
          <Panel title="Schema comparison results">
            {(report.mismatches ?? []).length === 0 && (report.missing ?? []).length === 0 && (report.extra ?? []).length === 0 ? (
              <span className="good small">Every operation matches the official spec exactly.</span>
            ) : (
              <ul className="small" style={{ margin: 0, paddingLeft: 18, maxHeight: '20rem', overflow: 'auto' }}>
                {report.mismatches.map((m, i) => (
                  <li key={i} className="wrap-any">
                    <code>{m.action}</code> · {m.where}: {m.detail}
                  </li>
                ))}
                {report.missing.map((m) => (
                  <li key={`m-${m}`} className="bad wrap-any">
                    missing: {m}
                  </li>
                ))}
                {report.extra.map((m) => (
                  <li key={`e-${m}`} className="warn wrap-any">
                    extra: {m}
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </>
  )
}

function Evidence({ product, actions, replays }: { product: string; actions: ActionSummary[]; replays: ReplayRecord[] }) {
  const [open, setOpen] = useState<ReplayRecord | null>(null)
  const close = useCallback(() => setOpen(null), [])
  const captured = actions.filter((a) => a.visibility !== 'public')
  const replayed = actions.filter((a) => a.replay !== 'not_run')
  const verified = actions.filter((a) => a.replay === 'passed')
  // latest passing run per private action, done by a fresh agent through the web app session
  const freshPrivate = useMemo(() => {
    const seen = new Map<string, ReplayRecord>()
    for (const r of replays) {
      if (r.visibility !== 'public' && r.route === 'private' && r.by_fresh_agent && r.status === 'passed' && !seen.has(r.action_id)) seen.set(r.action_id, r)
    }
    return [...seen.values()]
  }, [replays])

  return (
    <>
      <div className="grid cols-3">
        <Metric label="Captured" value={captured.length} sub="private and both actions, each from a recorded web app call" />
        <Metric label="Replayed" value={replayed.length} sub="actions sent for real with a connected account" />
        <Metric label="Verified" value={verified.length} tone={verified.length ? 'good' : ''} sub="the product answered and the result was checked" />
      </div>
      <Panel title="Private actions replayed by a fresh agent" icon={<Bot size={16} />} flush>
        {freshPrivate.length === 0 ? (
          <Empty title="None yet">Ask the Agent Chat something only the web app can answer.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Endpoint</th>
                  <th>Result</th>
                  <th>When</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {freshPrivate.map((r) => (
                  <tr key={r.id}>
                    <td>
                      {r.action_name} <VisibilityBadge value={r.visibility} />
                    </td>
                    <td className="ep">
                      <div className="endpoint" title={r.endpoint}>
                        <span className="path">{r.endpoint}</span>
                      </div>
                    </td>
                    <td>
                      <ReplayBadge status={r.status} />
                    </td>
                    <td className="muted small nowrap">{ago(r.started_at)}</td>
                    <td>
                      <button type="button" className="btn sm" onClick={() => setOpen(r)}>
                        <FileSearch size={14} /> Evidence
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      <Panel title="Recent replays" flush>
        {replays.length === 0 ? (
          <Empty title="No action ran yet" />
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Label</th>
                  <th>Route</th>
                  <th>Result</th>
                  <th>Check</th>
                  <th>By</th>
                  <th>When</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {replays.slice(0, 25).map((r) => (
                  <tr key={r.id}>
                    <td>{r.action_name}</td>
                    <td>
                      <VisibilityBadge value={r.visibility} />
                    </td>
                    <td className="muted small">{routeLabel(r.route)}</td>
                    <td>
                      <ReplayBadge status={r.status} />
                    </td>
                    <td className="small">
                      {r.verification ? <span className={r.verification.passed ? 'good' : 'bad'}>{r.verification.passed ? 'passed' : 'failed'}</span> : <span className="muted">—</span>}
                    </td>
                    <td className="muted small">{r.by_fresh_agent ? 'fresh agent' : 'user'}</td>
                    <td className="muted small nowrap">{ago(r.started_at)}</td>
                    <td>
                      <button type="button" className="btn sm" onClick={() => setOpen(r)} aria-label={`Evidence of ${r.action_name}`}>
                        <FileSearch size={14} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {open && (
        <Drawer title={open.action_name} onClose={close} head={<Badge>sanitized request and response</Badge>}>
          <ReplayCard record={open} />
        </Drawer>
      )}
      <p className="muted small">Evidence is redacted before it is stored: no credentials, cookies or personal values. Product: {product}.</p>
    </>
  )
}

export default function VerificationPage({ ws }: { ws: Workspace }) {
  const product = ws.version?.product ?? null
  const [report, setReport] = useState<VerificationDetail | null | undefined>(undefined)
  const [actions, setActions] = useState<ActionSummary[]>([])
  const [replays, setReplays] = useState<ReplayRecord[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!product) return
    let stop = false
    Promise.all([
      api<VerificationDetail>(`/api/catalogs/${product}/verifications/latest`).catch(() => null),
      api<ActionSummary[]>(`/api/catalogs/${product}/actions?limit=500`),
      api<ReplayRecord[]>(`/api/replays/${product}?limit=200`),
    ])
      .then(([r, a, rp]) => {
        if (stop) return
        setReport(r)
        setActions(a)
        setReplays(rp)
      })
      .catch((e: unknown) => !stop && setError(errorText(e)))
    return () => {
      stop = true
    }
  }, [product])

  async function verifyNow() {
    if (!product) return
    setBusy(true)
    setError(null)
    try {
      setReport(await api<VerificationDetail>(`/api/catalogs/${product}/verifications`, { method: 'POST' }))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  if (!ws.loaded) return <Loading />
  if (!product)
    return (
      <Panel>
        <Empty title="No catalog yet" icon={<ShieldCheck size={28} />}>
          Run a discovery first.
        </Empty>
      </Panel>
    )

  return (
    <>
      <PageHead
        title="Verification"
        text="The public catalog compared with the official OpenAPI specs, and the private actions proven by real runs."
        actions={
          <button type="button" className="btn primary" onClick={() => void verifyNow()} disabled={busy}>
            <RefreshCw size={16} className={busy ? 'spin' : ''} /> {busy ? 'Verifying…' : 'Verify now'}
          </button>
        }
      />
      <ErrorAlert error={error} />
      {report === undefined && !error ? (
        <Loading />
      ) : (
        <div className="stack">
          <h2>Official OpenAPI coverage</h2>
          {report ? <Coverage report={report} current={ws.version?.version ?? 0} /> : <Panel><Empty title="Not verified yet">Click Verify now.</Empty></Panel>}
          <h2 style={{ marginTop: 8 }}>Runs and evidence</h2>
          <Evidence product={product} actions={actions} replays={replays} />
        </div>
      )}
    </>
  )
}
