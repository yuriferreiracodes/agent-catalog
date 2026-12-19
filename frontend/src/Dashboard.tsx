import { useEffect, useState } from 'react'
import { api, errorText } from './api'
import type { ActionSummary, CatalogVersion, ReplayRecord, Verification } from './types'

type Health = { status: string; env: string; mongodb: string }
type Connection = { api_key: { hint: string } | null; session: { expired: boolean; expires_at: string } | null }
type Page = 'connect' | 'discovery' | 'catalog' | 'chat'

const LABELS = ['public', 'both', 'private'] as const
const RUN_STATES = ['passed', 'failed', 'unverified', 'not_run'] as const

function Bar({ counts, total }: { counts: Record<string, number>; total: number }) {
  return (
    <div className="bar" role="img" aria-label={LABELS.map((l) => `${l} ${counts[l] ?? 0}`).join(', ')}>
      {LABELS.map((l) => (
        <span key={l} className={`seg ${l}`} style={{ width: `${((counts[l] ?? 0) / Math.max(total, 1)) * 100}%` }} />
      ))}
    </div>
  )
}

function Stat({ label, value, tone }: { label: string; value: string | number; tone?: string }) {
  return (
    <div className="stat">
      <span className={`value ${tone ?? ''}`}>{value}</span>
      <span className="muted">{label}</span>
    </div>
  )
}

type Overview = {
  health: Health | null
  version: CatalogVersion | null
  verification: Verification | null
  actions: ActionSummary[]
  replays: ReplayRecord[]
  connection: Connection | null
}

async function fetchOverview(): Promise<Overview> {
  // /api/health answers 503 with a JSON body when MongoDB is down: read the body either way
  const health = (await fetch('/api/health').then((r) => r.json())) as Health
  const version = (await api<CatalogVersion[]>('/api/catalogs'))[0] ?? null
  if (!version) return { health, version, verification: null, actions: [], replays: [], connection: null }
  const p = version.product
  const [actions, replays, connection, verification] = await Promise.all([
    api<ActionSummary[]>(`/api/catalogs/${p}/actions?limit=500`),
    api<ReplayRecord[]>(`/api/replays/${p}?limit=10`),
    api<Connection>(`/api/connections/${p}`),
    api<Verification>(`/api/catalogs/${p}/verifications/latest`).catch(() => null),
  ])
  return { health, version, verification, actions, replays, connection }
}

export default function Dashboard({ go }: { go: (page: Page) => void }) {
  const [data, setData] = useState<Overview | null>(null)
  const [fresh, setFresh] = useState<Verification | null>(null) // from "Verify now"
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let stop = false
    fetchOverview()
      .then((found) => !stop && setData(found))
      .catch((e: unknown) => !stop && setError(errorText(e)))
    return () => {
      stop = true
    }
  }, [])

  const { health, version, actions, replays, connection } = data ?? {
    health: null,
    version: null,
    actions: [],
    replays: [],
    connection: null,
  }
  const verification = fresh ?? data?.verification ?? null
  const loaded = data !== null || error !== null

  async function verifyNow() {
    if (!version) return
    setBusy(true)
    setError(null)
    try {
      setFresh(await api<Verification>(`/api/catalogs/${version.product}/verifications`, { method: 'POST' }))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  const runs: Record<string, Record<string, number>> = {}
  for (const a of actions) {
    runs[a.visibility] ??= {}
    runs[a.visibility][a.replay] = (runs[a.visibility][a.replay] ?? 0) + 1
  }
  const s = verification?.summary

  return (
    <>
      <section className="card">
        <h2>Overview</h2>
        {error && <p className="bad">{error}</p>}
        {!loaded && <p className="muted">Loading…</p>}
        {health && (
          <p className="muted">
            API <strong className={health.status === 'ok' ? 'good' : 'bad'}>{health.status}</strong> ({health.env}) · MongoDB{' '}
            <strong className={health.mongodb === 'ok' ? 'good' : 'bad'}>{health.mongodb}</strong>
            {connection && (
              <>
                {' '}
                · API key {connection.api_key ? <strong className="good">connected</strong> : 'not connected'} · session{' '}
                {connection.session && !connection.session.expired ? (
                  <strong className="good">connected</strong>
                ) : (
                  <button type="button" onClick={() => go('connect')}>
                    connect
                  </button>
                )}
              </>
            )}
          </p>
        )}
        {loaded && !version && (
          <p>
            No catalog yet.{' '}
            <button onClick={() => go('discovery')}>Start a discovery</button>
          </p>
        )}
        {version && (
          <>
            <h3>
              {version.product}: {version.counts.total} actions{' '}
              <span className="muted">
                (version {version.version}, {new Date(version.created_at).toLocaleString()}, from {version.source})
              </span>
            </h3>
            <Bar counts={version.counts} total={version.counts.total} />
            <div className="stats">
              <Stat label="public: documented API only" value={version.counts.public ?? 0} />
              <Stat label="both: API, also used by the web app" value={version.counts.both ?? 0} />
              <Stat label="private: web app only" value={version.counts.private ?? 0} />
            </div>
            <div className="row">
              <button onClick={() => go('catalog')}>Browse the catalog</button>
              <button type="button" onClick={() => go('chat')}>
                Open the chat agent
              </button>
            </div>
          </>
        )}
      </section>

      {version && (
        <section className="card">
          <h2>Coverage of the public API</h2>
          <p className="muted">
            An independent verifier downloads the official OpenAPI specs again and compares them with the catalog, action by
            action, schema by schema.
          </p>
          {s ? (
            <>
              <div className="stats">
                <Stat label="coverage" value={`${s.coverage_percent}%`} tone={s.coverage_percent === 100 ? 'good' : 'bad'} />
                <Stat label="official operations" value={s.official_operations} />
                <Stat label="exact matches" value={s.exact} tone={s.exact === s.official_operations ? 'good' : ''} />
                <Stat label="schema mismatches" value={s.mismatches} tone={s.mismatches ? 'bad' : 'good'} />
                <Stat label="missing / extra" value={`${s.missing} / ${s.extra}`} tone={s.missing + s.extra ? 'bad' : 'good'} />
                <Stat label="duplicates" value={s.duplicate_errors} tone={s.duplicate_errors ? 'bad' : 'good'} />
              </div>
              <p>
                Result: <strong className={verification.ok ? 'good' : 'bad'}>{verification.ok ? 'PASS' : 'FAIL'}</strong>{' '}
                <span className="muted">
                  (catalog version {verification.version}, {new Date(verification.created_at).toLocaleString()},{' '}
                  {verification.sources.length} spec files)
                </span>
                {version.version !== verification.version && (
                  <span className="muted"> · made for an older version: verify again</span>
                )}
              </p>
              <details>
                <summary>By category ({Object.keys(verification.by_category).length})</summary>
                <table className="actions">
                  <thead>
                    <tr>
                      <th>Category</th>
                      <th>Official</th>
                      <th>Exact</th>
                      <th>Missing</th>
                      <th>Coverage</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(verification.by_category).map(([name, c]) => (
                      <tr key={name}>
                        <td>{name}</td>
                        <td>{c.official}</td>
                        <td>{c.exact}</td>
                        <td>{c.missing}</td>
                        <td className={c.coverage_percent === 100 ? 'good' : 'bad'}>{c.coverage_percent}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </details>
            </>
          ) : (
            <p className="muted">No verification yet.</p>
          )}
          <div className="row" style={{ marginTop: 12 }}>
            <button type="button" onClick={() => void verifyNow()} disabled={busy}>
              {busy ? 'Verifying…' : 'Verify now'}
            </button>
          </div>
        </section>
      )}

      {version && (
        <section className="card">
          <h2>Actions run for real</h2>
          <p className="muted">
            Last run of each action (from the catalog page, the chat agent or the CLI). <strong>passed</strong> = the product
            answered and the result was checked in the product.
          </p>
          <table className="actions">
            <thead>
              <tr>
                <th>Label</th>
                {RUN_STATES.map((r) => (
                  <th key={r}>{r.replace('_', ' ')}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {LABELS.map((l) => (
                <tr key={l}>
                  <td>
                    <span className={`tag ${l}`}>{l}</span>
                  </td>
                  {RUN_STATES.map((r) => (
                    <td key={r} className={r === 'passed' && runs[l]?.[r] ? 'good' : r === 'failed' && runs[l]?.[r] ? 'bad' : ''}>
                      {runs[l]?.[r] ?? 0}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <h3>Latest runs</h3>
          {replays.length === 0 ? (
            <p className="muted">No action was run yet.</p>
          ) : (
            <ul className="plain">
              {replays.map((r) => (
                <li key={r.id}>
                  <span className={r.status === 'passed' ? 'good' : r.status === 'failed' ? 'bad' : 'muted'}>{r.status}</span>{' '}
                  {r.action_name} <span className={`tag ${r.visibility}`}>{r.visibility}</span>{' '}
                  <span className="muted">
                    via {r.route} · {r.message} · {new Date(r.started_at).toLocaleString()}
                    {r.by_fresh_agent && ' · fresh agent'}
                    {r.verification && ` · check ${r.verification.passed ? 'passed' : 'failed'}`}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </>
  )
}
