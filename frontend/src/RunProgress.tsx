import { useEffect, useRef } from 'react'
import type { Run } from './types'

// One discovery run: status, the live event list (SSE) and the result.
export default function RunProgress({ run, onOpenCatalog }: { run: Run; onOpenCatalog?: () => void }) {
  const list = useRef<HTMLOListElement>(null)
  const count = run.events?.length ?? 0
  useEffect(() => {
    const el = list.current
    if (el) el.scrollTop = el.scrollHeight // follow the newest event
  }, [count])
  const result = run.result
  return (
    <div aria-live="polite">
      <h3>
        Run: <span className={run.status === 'failed' ? 'bad' : run.status === 'succeeded' ? 'good' : ''}>{run.status}</span>
        {(run.status === 'queued' || run.status === 'running') && <span className="muted"> · live</span>}
      </h3>
      <ol className="events" ref={list}>
        {(run.events ?? []).map((ev, i) => (
          <li key={i}>
            <code>{ev.stage}</code> {ev.message}
          </li>
        ))}
      </ol>
      {run.error && <p className="bad">{run.error}</p>}
      {result && (
        <p>
          Catalog version <strong>{result.version}</strong>
          {result.new_version ? ' (new)' : ' (no changes)'}:{' '}
          {Object.entries(result.counts)
            .map(([k, n]) => `${k} ${n}`)
            .join(', ')}
          .
          {result.private_found != null && (
            <>
              {' '}
              <strong>{result.private_found}</strong> private business actions found ({result.same_as_public} the same as a public
              action, {result.noise_skipped} endpoints skipped as noise, named by {result.named_by}).
            </>
          )}
          {result.coverage_percent != null && (
            <>
              {' '}
              Verified against the official spec: {result.coverage_percent}% coverage,{' '}
              <span className={result.verification_ok ? 'good' : 'bad'}>{result.verification_ok ? 'PASS' : 'FAIL'}</span>.
            </>
          )}{' '}
          {onOpenCatalog && (
            <button type="button" onClick={onOpenCatalog}>
              Open the catalog
            </button>
          )}
        </p>
      )}
    </div>
  )
}
