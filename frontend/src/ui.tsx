// Small shared pieces: badges, panels, states, tabs, drawer and pagination.
import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { ChevronLeft, ChevronRight, CircleCheck, CircleX, Inbox, Info, LoaderCircle, TriangleExclamationPoint, X } from 'lucide-react'
import type { ReplayStatus, Visibility } from './types'

export type Tone = 'success' | 'warning' | 'danger' | 'primary' | 'neutral'

export function Badge({ tone = 'neutral', children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return (
    <span className={`badge ${tone === 'neutral' ? '' : tone}`} title={title}>
      {children}
    </span>
  )
}

const VISIBILITY_HELP: Record<Visibility, string> = {
  public: 'In the documented API only',
  private: 'Only in the signed-in web app',
  both: 'In the documented API and used by the web app',
}

export function VisibilityBadge({ value }: { value: Visibility | string }) {
  const v = value as Visibility
  return (
    <span className={`badge ${v}`} title={VISIBILITY_HELP[v]}>
      {v}
    </span>
  )
}

export function MethodBadge({ method }: { method: string }) {
  return <span className={`method ${method}`}>{method}</span>
}

const REPLAY_TONE: Record<string, Tone> = { passed: 'success', failed: 'danger', unverified: 'warning', not_run: 'neutral' }
const REPLAY_LABEL: Record<string, string> = {
  passed: 'Verified',
  failed: 'Failed',
  unverified: 'Unverified',
  not_run: 'Not run',
}
const REPLAY_HELP: Record<string, string> = {
  passed: 'Ran for real and the result was checked in the product',
  failed: 'Ran for real and failed, or the check failed',
  unverified: 'Ran for real, but no read action could check the result',
  not_run: 'Never ran with a real account',
}

export function ReplayBadge({ status }: { status: ReplayStatus | string }) {
  return (
    <Badge tone={REPLAY_TONE[status] ?? 'neutral'} title={REPLAY_HELP[status]}>
      {REPLAY_LABEL[status] ?? status}
    </Badge>
  )
}

export function Panel({
  title,
  icon,
  actions,
  children,
  flush,
  className,
}: {
  title?: ReactNode
  icon?: ReactNode
  actions?: ReactNode
  children: ReactNode
  flush?: boolean
  className?: string
}) {
  return (
    <section className={`panel ${className ?? ''}`}>
      {title && (
        <div className="panel-head">
          <h2>
            {icon}
            {title}
          </h2>
          {actions && <div className="end">{actions}</div>}
        </div>
      )}
      <div className={`panel-body ${flush ? 'flush' : ''}`}>{children}</div>
    </section>
  )
}

export function PageHead({ title, text, actions }: { title: string; text?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {text && <p>{text}</p>}
      </div>
      {actions && <div className="row">{actions}</div>}
    </div>
  )
}

export function Loading({ text = 'Loading…' }: { text?: string }) {
  return (
    <div className="state" role="status">
      <LoaderCircle size={20} className="spin" />
      <span>{text}</span>
    </div>
  )
}

export function Empty({ title, children, icon }: { title: string; children?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="state">
      {icon ?? <Inbox size={28} />}
      <strong>{title}</strong>
      {children}
    </div>
  )
}

type AlertTone = 'danger' | 'warning' | 'info' | 'success'
const ALERT_ICON: Record<AlertTone, ReactNode> = {
  danger: <CircleX size={16} />,
  warning: <TriangleExclamationPoint size={16} />,
  info: <Info size={16} />,
  success: <CircleCheck size={16} />,
}

export function Alert({ tone = 'info', children }: { tone?: AlertTone; children: ReactNode }) {
  return (
    <div className={`alert ${tone}`} role={tone === 'danger' ? 'alert' : undefined}>
      {ALERT_ICON[tone]}
      <div className="grow">{children}</div>
    </div>
  )
}

export function ErrorAlert({ error }: { error: string | null }) {
  return error ? <Alert tone="danger">{error}</Alert> : null
}

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  label,
}: {
  tabs: { id: T; label: string; icon?: ReactNode }[]
  value: T
  onChange: (id: T) => void
  label: string
}) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {tabs.map((t) => (
        <button key={t.id} role="tab" aria-selected={value === t.id} id={`tab-${t.id}`} onClick={() => onChange(t.id)} type="button">
          {t.icon}
          {t.label}
        </button>
      ))}
    </div>
  )
}

export function Drawer({ title, onClose, children, head }: { title: ReactNode; onClose: () => void; children: ReactNode; head?: ReactNode }) {
  const panel = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    panel.current?.focus()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      opener?.focus()
    }
  }, [onClose])
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <div className="drawer" role="dialog" aria-modal="true" aria-label={typeof title === 'string' ? title : 'Details'} ref={panel} tabIndex={-1}>
        <div className="drawer-head">
          <div className="grow stack tight">
            <h2 className="wrap-any">{title}</h2>
            {head}
          </div>
          <button type="button" className="btn ghost icon" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="drawer-body">{children}</div>
      </div>
    </>
  )
}

export function Pager({
  page,
  pages,
  total,
  size,
  onPage,
  onSize,
}: {
  page: number
  pages: number
  total: number
  size: number
  onPage: (p: number) => void
  onSize: (s: number) => void
}) {
  const from = total === 0 ? 0 : page * size + 1
  const to = Math.min(total, (page + 1) * size)
  return (
    <div className="pager">
      <span className="muted">
        {from}–{to} of {total}
      </span>
      <div className="end">
        <label className="check muted">
          Rows
          <select value={size} onChange={(e) => onSize(Number(e.target.value))} aria-label="Rows per page">
            {[25, 50, 100].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="btn sm" onClick={() => onPage(page - 1)} disabled={page === 0} aria-label="Previous page">
          <ChevronLeft size={16} />
        </button>
        <span className="muted small">
          {pages === 0 ? 0 : page + 1} / {pages}
        </span>
        <button type="button" className="btn sm" onClick={() => onPage(page + 1)} disabled={page >= pages - 1} aria-label="Next page">
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  )
}

export function Json({ value, label }: { value: unknown; label: ReactNode }) {
  return (
    <details className="box">
      <summary>{label}</summary>
      <pre>{JSON.stringify(value, null, 2)}</pre>
    </details>
  )
}
