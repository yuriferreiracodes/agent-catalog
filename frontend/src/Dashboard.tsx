import { useCallback, useEffect, useMemo, useState } from 'react'
import { Bot, FileSearch, Library, RefreshCw, ScanSearch, ShieldCheck } from 'lucide-react'
import { allActions, allPages, api, errorText } from './api'
import type { Workspace } from './App'
import { ago, when } from './format'
import { ReplayCard } from './ReplayView'
import type { ActionSummary, ReplayRecord, VerificationDetail } from './types'
import { Alert, Badge, Drawer, Empty, ErrorAlert, Loading, PageHead, Panel } from './ui'

const LABELS = ['public', 'private', 'both'] as const

type Overview = { verification: VerificationDetail | null; actions: ActionSummary[]; replays: ReplayRecord[] }

async function fetchOverview(product: string): Promise<Overview> {
  const [actions, replays, verification] = await Promise.all([
    allActions<ActionSummary>(product),
    allPages<ReplayRecord>(`/api/replays/${product}`, 200), // every run: the table shows each counted action's latest fresh-agent pass
    api<VerificationDetail>(`/api/catalogs/${product}/verifications/latest`).catch(() => null),
  ])
  return { verification, actions, replays }
}

function Metric({ label, value, sub, tone }: { label: string; value: string | number; sub: string; tone?: string }) {
  return (
    <div className="panel metric">
      <span className="label">{label}</span>
      <span className={`value ${tone ?? ''}`}>{value}</span>
      <span className="sub">{sub}</span>
    </div>
  )
}

// private actions whose last run passed (the catalog status, as in the README), each with the
// latest passing run by a fresh agent through the web app session
function freshPrivateRuns(replays: ReplayRecord[], actions: ActionSummary[]): ReplayRecord[] {
  const passed = new Set(actions.filter((a) => a.visibility === 'private' && a.replay === 'passed').map((a) => a.id))
  const seen = new Map<string, ReplayRecord>()
  for (const r of replays) {
    if (passed.has(r.action_id) && r.route === 'private' && r.by_fresh_agent && r.status === 'passed' && !seen.has(r.action_id)) {
      seen.set(r.action_id, r)
    }
  }
  return [...seen.values()]
}

export default function Dashboard({ ws }: { ws: Workspace }) {
  const { version, go } = ws
  const product = version?.product ?? null
  const [data, setData] = useState<Overview | null>(null)
  const [fresh, setFresh] = useState<VerificationDetail | null>(null) // from "Verify now"
  const [open, setOpen] = useState<ReplayRecord | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const close = useCallback(() => setOpen(null), [])

  useEffect(() => {
    if (!product) return
    let stop = false
    fetchOverview(product)
      .then((found) => !stop && setData(found))
      .catch((e: unknown) => !stop && setError(errorText(e)))
    return () => {
      stop = true
    }
  }, [product])

  const freshPrivate = useMemo(() => freshPrivateRuns(data?.replays ?? [], data?.actions ?? []), [data])

  async function verifyNow() {
    if (!product) return
    setBusy(true)
    setError(null)
    try {
      setFresh(await api<VerificationDetail>(`/api/catalogs/${product}/verifications`, { method: 'POST' }))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  if (!ws.loaded) return <Loading />
  if (!version)
    return (
      <Panel>
        <Empty title="No catalog yet" icon={<Library size={28} />}>
          <span>Start with a public discovery: it finds the product&apos;s documented API from its website.</span>
          <button type="button" className="btn primary" onClick={() => go('discovery')}>
            <ScanSearch size={16} /> Start discovery
          </button>
        </Empty>
      </Panel>
    )
  if (error && !data) return <ErrorAlert error={error} />
  if (!data) return <Loading />

  const report = fresh ?? data.verification
  const s = report?.summary
  const captured = data.actions.filter((a) => a.visibility === 'private').length
  const verified = data.actions.filter((a) => a.replay === 'passed').length
  const total = version.counts.total ?? 0
  const cats = report ? Object.entries(report.by_category).sort((a, b) => b[1].official - a[1].official) : []

  return (
    <>
      <PageHead
        title="Overview"
        text={`Catalog version ${version.version} of ${version.product}, ${when(version.created_at)}.`}
        actions={
          <button type="button" className="btn" onClick={() => void verifyNow()} disabled={busy}>
            <RefreshCw size={16} className={busy ? 'spin' : ''} /> {busy ? 'Verifying…' : 'Verify now'}
          </button>
        }
      />
      <div className="stack">
        <ErrorAlert error={error} />
        <div className="grid cols-4">
          <Metric label="Catalog actions" value={total} sub={`${version.counts.public ?? 0} public · ${version.counts.private ?? 0} private · ${version.counts.both ?? 0} both`} />
          <Metric
            label="Public API coverage"
            value={s ? `${s.coverage_percent}%` : '—'}
            tone={s ? (s.coverage_percent === 100 ? 'good' : 'warn') : ''}
            sub={s ? `${s.exact}/${s.official_operations} official operations, schema by schema` : 'Not verified yet'}
          />
          <Metric label="Private actions captured" value={captured} sub="each one from a recorded web app call" />
          <Metric label="Replayed by a fresh agent" value={freshPrivate.length} tone={freshPrivate.length ? 'good' : ''} sub={`private actions · ${verified} actions verified in total`} />
        </div>

        <Panel
          title="Action distribution"
          actions={
            <button type="button" className="btn sm" onClick={() => go('catalog')}>
              Open catalog
            </button>
          }
        >
          <div className="dist" role="img" aria-label={LABELS.map((l) => `${l} ${version.counts[l] ?? 0}`).join(', ')}>
            {LABELS.map((l) => (
              <span key={l} className={`seg ${l}`} style={{ width: `${((version.counts[l] ?? 0) / Math.max(total, 1)) * 100}%` }} />
            ))}
          </div>
          <div className="legend">
            <span>
              <i className="dot public" /> <strong>{version.counts.public ?? 0}</strong> public <span className="muted">documented API only</span>
            </span>
            <span>
              <i className="dot private" /> <strong>{version.counts.private ?? 0}</strong> private <span className="muted">web app only</span>
            </span>
            <span>
              <i className="dot both" /> <strong>{version.counts.both ?? 0}</strong> both <span className="muted">API, also used by the web app</span>
            </span>
          </div>
        </Panel>

        <Panel title="Public API verification" icon={<ShieldCheck size={16} />}>
          {report && s ? (
            <>
              <Alert tone={report.ok ? 'success' : 'danger'}>
                <strong>{report.ok ? 'PASS' : 'FAIL'}</strong> · {s.exact} exact · {s.mismatches} schema mismatches · {s.missing} missing · {s.extra} extra ·{' '}
                {s.duplicate_errors} duplicates. Compared with {report.sources.length} official spec files, downloaded again by an independent verifier (
                {ago(report.created_at)}).
                {report.version !== version.version && <span> Made for an older catalog version: verify again.</span>}
              </Alert>
              {(report.mismatches?.length ?? 0) + (report.missing?.length ?? 0) > 0 && (
                <ul className="small" style={{ margin: 0, paddingLeft: 18, maxHeight: '14rem', overflow: 'auto' }}>
                  {report.mismatches.map((m, i) => (
                    <li key={i} className="wrap-any">
                      <code>{m.action}</code> · {m.where}: {m.detail}
                    </li>
                  ))}
                  {report.missing.map((m) => (
                    <li key={m} className="bad wrap-any">
                      missing: {m}
                    </li>
                  ))}
                </ul>
              )}
              <details className="box">
                <summary>Coverage by category ({cats.length})</summary>
                <div className="table-wrap">
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Category</th>
                        <th className="num">Official</th>
                        <th className="num">Exact</th>
                        <th className="num">Missing</th>
                        <th className="num">Coverage</th>
                      </tr>
                    </thead>
                    <tbody>
                      {cats.map(([name, c]) => (
                        <tr key={name}>
                          <td>{name}</td>
                          <td className="num">{c.official}</td>
                          <td className="num">{c.exact}</td>
                          <td className={`num ${c.missing ? 'bad' : ''}`}>{c.missing}</td>
                          <td className={`num ${c.coverage_percent === 100 ? 'good' : 'warn'}`}>{c.coverage_percent}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </>
          ) : (
            <Empty title="Not verified yet">Click Verify now.</Empty>
          )}
        </Panel>

        <Panel title="Private actions replayed by a fresh agent" icon={<Bot size={16} />} flush>
          {freshPrivate.length === 0 ? (
            <Empty title="None yet">
              <span>Start a new chat and ask something only the web app can answer.</span>
              <button type="button" className="btn" onClick={() => go('chat')}>
                Open Agent Chat
              </button>
            </Empty>
          ) : (
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>Action</th>
                    <th>Endpoint (web app API)</th>
                    <th>Result</th>
                    <th>When</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {freshPrivate.map((r) => (
                    <tr key={r.id}>
                      <td>{r.action_name}</td>
                      <td className="ep">
                        <div className="endpoint" title={r.endpoint}>
                          <span className="path">{r.endpoint}</span>
                        </div>
                      </td>
                      <td>
                        <Badge tone="success">Verified</Badge>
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
      </div>
      {open && (
        <Drawer title={open.action_name} onClose={close} head={<span className="muted small">Sanitized request and response</span>}>
          <ReplayCard record={open} />
        </Drawer>
      )}
    </>
  )
}
