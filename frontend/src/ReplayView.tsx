import { useEffect, useState } from 'react'
import { ExternalLink } from 'lucide-react'
import { api, errorText } from './api'
import type { ReplayRecord } from './types'
import { routeLabel, when } from './format'
import { Badge, ErrorAlert, Json, Loading, ReplayBadge, VisibilityBadge } from './ui'

// The result of one action run: outcome, how it was checked in the product, and the redacted calls.
export function ReplayCard({ record }: { record: ReplayRecord }) {
  const check = record.verification
  return (
    <div className="replay">
      <div className="row">
        <ReplayBadge status={record.status} />
        <strong>{record.action_name}</strong>
        <VisibilityBadge value={record.visibility} />
        <Badge tone={record.route === 'private' ? 'primary' : 'neutral'}>via {routeLabel(record.route)}</Badge>
        {record.by_fresh_agent && <Badge title={record.chat ? `Run in chat ${record.chat}` : undefined}>fresh agent{record.chat ? ` · chat ${record.chat}` : ''}</Badge>}
      </div>
      {record.endpoint && <div className="endpoint wrap-any">{record.endpoint}</div>}
      <dl className="kv small">
        <dt>Outcome</dt>
        <dd>
          {record.outcome}: {record.message} <span className="muted">· {record.duration_ms} ms · {when(record.started_at)}</span>
        </dd>
        <dt>Check in product</dt>
        <dd>
          {check ? (
            <span className={check.passed ? 'good' : 'bad'}>
              {check.passed ? 'Passed' : 'Failed'}: {check.message}
            </span>
          ) : record.sent && record.effect !== 'read' ? (
            <span className="warn">No read action could check this change.</span>
          ) : (
            <span className="muted">A read: the answer itself is the result.</span>
          )}
        </dd>
        {check && check.problems.length > 0 && (
          <>
            <dt>Problems</dt>
            <dd className="bad">{check.problems.join('; ')}</dd>
          </>
        )}
        {record.schema_problems.length > 0 && (
          <>
            <dt>Schema notes</dt>
            <dd className="warn">The answer differs from the documented schema: {record.schema_problems.join('; ')}</dd>
          </>
        )}
      </dl>
      {record.samples.map((s) => (
        <Json
          key={s.role}
          value={s}
          label={
            <>
              {s.role === 'action' ? 'Request and response' : 'Check request and response'}{' '}
              <span className="muted small">
                {s.request.method} → {s.response?.status ?? 'not sent'} · redacted
              </span>
            </>
          }
        />
      ))}
      <a href={`/api/replays/${record.product}/${record.id}`} target="_blank" rel="noreferrer" className="small row" style={{ gap: 4 }}>
        Evidence record <ExternalLink size={12} />
      </a>
    </div>
  )
}

// Loads a replay record by id (from the chat, the catalog or verification) and shows it.
export function ReplayById({ product, id }: { product: string; id: string }) {
  const [record, setRecord] = useState<ReplayRecord | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api<ReplayRecord>(`/api/replays/${product}/${id}`)
      .then(setRecord)
      .catch((e: unknown) => setError(errorText(e)))
  }, [product, id])
  if (error) return <ErrorAlert error={error} />
  if (!record) return <Loading />
  return <ReplayCard record={record} />
}
