import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { Activity, CirclePlay, Library, ScanSearch, Server, ShieldCheck } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import type { ActionSummary, ReplayRecord, Run, Verification } from './types'
import { ago, runTone, when } from './format'
import { Badge, Empty, ErrorAlert, Loading, PageHead, Panel, ReplayBadge, VisibilityBadge } from './ui'

type Health = { status: string; env: string; mongodb: string }
const LABELS = ['public', 'private', 'both'] as const

type Overview = {
  health: Health | null
  verification: Verification | null
  actions: ActionSummary[]
  replays: ReplayRecord[]
  discovery: Run | null
}

async function fetchOverview(product: string | null): Promise<Overview> {
  // /api/health answers 503 with a JSON body when MongoDB is down: read the body either way
  const health = (await fetch('/api/health')
    .then((r) => r.json())
    .catch(() => null)) as Health | null
  const discovery = (await api<Run[]>('/api/discoveries?limit=1').catch(() => []))[0] ?? null
  if (!product) return { health, verification: null, actions: [], replays: [], discovery }
  const [actions, replays, verification] = await Promise.all([
    api<ActionSummary[]>(`/api/catalogs/${product}/actions?limit=500`),
    api<ReplayRecord[]>(`/api/replays/${product}?limit=8`),
    api<Verification>(`/api/catalogs/${product}/verifications/latest`).catch(() => null),
  ])
  return { health, verification, actions, replays, discovery }
}

function Metric({ label, value, sub, tone, icon }: { label: string; value: string | number; sub?: string; tone?: string; icon: ReactNode }) {
  return (
    <div className="panel metric">
      <span className="label">
        {icon}
        {label}
      </span>
      <span className={`value ${tone ?? ''}`}>{value}</span>
      {sub && <span className="sub">{sub}</span>}
    </div>
  )
}

export default function Dashboard({ ws }: { ws: Workspace }) {
  const { version, connection, go } = ws
  const product = version?.product ?? null
  const [data, setData] = useState<Overview | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!ws.loaded) return
    let stop = false
    fetchOverview(product)
      .then((found) => !stop && setData(found))
      .catch((e: unknown) => !stop && setError(errorText(e)))
    return () => {
      stop = true
    }
  }, [product, ws.loaded])

  if (error) return <ErrorAlert error={error} />
  if (!data) return <Loading />

  const { health, verification, actions, replays, discovery } = data
  const s = verification?.summary
  const count = (status: string) => actions.filter((a) => a.replay === status).length
  const verified = actions.filter((a) => a.replay === 'passed')
  const ran = actions.filter((a) => a.replay !== 'not_run')
  const privateVerified = verified.filter((a) => a.visibility !== 'public').length
  const total = version?.counts.total ?? 0

  return (
    <>
      <PageHead
        title="Overview"
        text={version ? `Catalog version ${version.version} of ${version.product}, made ${when(version.created_at)} from ${version.source}.` : undefined}
      />
      {!version ? (
        <Panel>
          <Empty title="No catalog yet" icon={<Library size={28} />}>
            <span>Start with a public discovery: it finds the product&apos;s documented API from its website.</span>
            <button type="button" className="btn primary" onClick={() => go('discovery')}>
              <ScanSearch size={16} /> Start discovery
            </button>
          </Empty>
        </Panel>
      ) : (
        <div className="stack">
          <div className="grid cols-4">
            <Metric
              icon={<Library size={14} />}
              label="Catalog actions"
              value={total}
              sub={`${version.counts.public ?? 0} public · ${version.counts.private ?? 0} private · ${version.counts.both ?? 0} both`}
            />
            <Metric
              icon={<ShieldCheck size={14} />}
              label="Public API coverage"
              value={s ? `${s.coverage_percent}%` : '—'}
              tone={s ? (s.coverage_percent === 100 ? 'good' : 'warn') : ''}
              sub={s ? `${s.exact}/${s.official_operations} official operations exact` : 'Not verified yet'}
            />
            <Metric
              icon={<CirclePlay size={14} />}
              label="Verified replays"
              value={verified.length}
              tone={verified.length ? 'good' : ''}
              sub={`${ran.length} actions ran for real · ${privateVerified} private or both`}
            />
            <Metric
              icon={<Activity size={14} />}
              label="Failed or unverified"
              value={count('failed') + count('unverified')}
              tone={count('failed') ? 'bad' : ''}
              sub={`${count('failed')} failed · ${count('unverified')} unverified`}
            />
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

          <div className="grid cols-2">
            <Panel
              title="Latest discovery"
              icon={<ScanSearch size={16} />}
              actions={
                <button type="button" className="btn sm" onClick={() => go('discovery')}>
                  Discovery
                </button>
              }
            >
              {discovery ? (
                <dl className="kv">
                  <dt>Status</dt>
                  <dd>
                    <Badge tone={runTone(discovery.status)}>{discovery.status}</Badge>
                  </dd>
                  <dt>Kind</dt>
                  <dd>
                    {discovery.kind}
                    {discovery.origin ? ` · ${discovery.origin}` : ''}
                  </dd>
                  <dt>Started</dt>
                  <dd>
                    {when(discovery.created_at)} <span className="muted">({ago(discovery.created_at)})</span>
                  </dd>
                  <dt>Result</dt>
                  <dd>
                    {discovery.result
                      ? `version ${discovery.result.version}${discovery.result.new_version ? ' (new)' : ' (no changes)'} · ${discovery.result.counts.total ?? 0} actions`
                      : (discovery.error ?? '—')}
                  </dd>
                </dl>
              ) : (
                <span className="muted">No discovery run yet.</span>
              )}
            </Panel>
            <Panel
              title="Latest verification"
              icon={<ShieldCheck size={16} />}
              actions={
                <button type="button" className="btn sm" onClick={() => go('verification')}>
                  Verification
                </button>
              }
            >
              {verification && s ? (
                <dl className="kv">
                  <dt>Result</dt>
                  <dd>
                    <Badge tone={verification.ok ? 'success' : 'danger'}>{verification.ok ? 'Passed' : 'Failed'}</Badge>
                  </dd>
                  <dt>Compared</dt>
                  <dd>
                    {s.exact} exact · {s.mismatches} mismatches · {s.missing} missing · {s.duplicate_errors} duplicates
                  </dd>
                  <dt>Catalog</dt>
                  <dd>
                    version {verification.version}
                    {verification.version !== version.version && <span className="warn"> · older than the current version</span>}
                  </dd>
                  <dt>When</dt>
                  <dd>
                    {when(verification.created_at)} <span className="muted">({verification.sources.length} spec files)</span>
                  </dd>
                </dl>
              ) : (
                <span className="muted">No verification yet.</span>
              )}
            </Panel>
          </div>

          <Panel title="Latest runs" icon={<CirclePlay size={16} />} flush>
            {replays.length === 0 ? (
              <Empty title="No action ran yet">Run one from the Action Catalog or the Agent Chat.</Empty>
            ) : (
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Action</th>
                      <th>Label</th>
                      <th>Route</th>
                      <th>Result</th>
                      <th>By</th>
                      <th>When</th>
                    </tr>
                  </thead>
                  <tbody>
                    {replays.map((r) => (
                      <tr key={r.id}>
                        <td>{r.action_name}</td>
                        <td>
                          <VisibilityBadge value={r.visibility} />
                        </td>
                        <td className="muted">{r.route === 'private' ? 'web app session' : 'public API'}</td>
                        <td>
                          <ReplayBadge status={r.status} />
                        </td>
                        <td className="muted">{r.by_fresh_agent ? 'fresh agent' : 'user'}</td>
                        <td className="muted nowrap">{ago(r.started_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      )}

      <details className="box" style={{ marginTop: 16 }}>
        <summary>
          <Server size={14} /> Infrastructure details
        </summary>
        <dl className="kv">
          <dt>API</dt>
          <dd className={health?.status === 'ok' ? 'good' : 'bad'}>
            {health?.status ?? 'unreachable'}
            {health ? ` (${health.env})` : ''}
          </dd>
          <dt>MongoDB</dt>
          <dd className={health?.mongodb === 'ok' ? 'good' : 'bad'}>{health?.mongodb ?? 'unknown'}</dd>
          <dt>API key</dt>
          <dd>{connection?.api_key ? `connected (${connection.api_key.hint})` : 'not connected'}</dd>
          <dt>Browser session</dt>
          <dd>
            {connection?.session
              ? connection.session.expired
                ? 'expired'
                : `connected until ${when(connection.session.expires_at)}`
              : 'not connected'}
          </dd>
        </dl>
      </details>
    </>
  )
}
