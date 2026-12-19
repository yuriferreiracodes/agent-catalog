import { useEffect, useState } from 'react'
import { api, errorText } from './api'
import type { ReplayRecord } from './types'

const statusClass = (status: string) => (status === 'passed' ? 'good' : status === 'failed' ? 'bad' : 'muted')

// The result of one action run: outcome, how it was checked in the product, and the redacted calls.
export function ReplayCard({ record }: { record: ReplayRecord }) {
  const check = record.verification
  return (
    <div className="replay stack">
      <div>
        <strong className={statusClass(record.status)}>{record.status}</strong> · {record.action_name}{' '}
        <span className={`tag ${record.visibility}`}>{record.visibility}</span>{' '}
        <span className="muted">
          via {record.route} · {record.outcome}: {record.message} · {record.duration_ms} ms
          {record.by_fresh_agent && ' · fresh agent'}
        </span>
      </div>
      {record.endpoint && <code className="muted">{record.endpoint}</code>}
      {check ? (
        <div>
          Check in the product:{' '}
          <span className={check.passed ? 'good' : 'bad'}>
            {check.passed ? 'passed' : 'failed'} ({check.message})
          </span>
          {check.problems.length > 0 && (
            <ul>
              {check.problems.map((p) => (
                <li key={p} className="bad">
                  {p}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        record.sent &&
        record.effect !== 'read' && <div className="muted">No read action could check this change in the product.</div>
      )}
      {record.schema_problems.length > 0 && (
        <div className="muted">
          The answer differs from the documented schema: {record.schema_problems.join('; ')}
        </div>
      )}
      {record.samples.map((s) => (
        <details key={s.role}>
          <summary>
            {s.role === 'action' ? 'Request and answer' : 'Check request and answer'} ({s.request.method} → {s.response?.status ?? 'not sent'})
            <span className="muted"> · redacted</span>
          </summary>
          <pre>{JSON.stringify(s, null, 2)}</pre>
        </details>
      ))}
      <a href={`/api/replays/${record.product}/${record.id}`} target="_blank" rel="noreferrer" className="muted">
        evidence {record.id}
      </a>
    </div>
  )
}

// Loads a replay record by id (from the chat or the catalog) and shows it.
export function ReplayById({ product, id }: { product: string; id: string }) {
  const [record, setRecord] = useState<ReplayRecord | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api<ReplayRecord>(`/api/replays/${product}/${id}`)
      .then(setRecord)
      .catch((e: unknown) => setError(errorText(e)))
  }, [product, id])
  if (error) return <p className="bad">{error}</p>
  if (!record) return <p className="muted">Loading…</p>
  return <ReplayCard record={record} />
}
