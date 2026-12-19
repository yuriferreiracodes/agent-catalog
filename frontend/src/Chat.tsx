import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Bot, CircleX, Hand, ShieldAlert, LoaderCircle, MessageSquare, Plus, Search, Send, ShieldCheck, User, Wrench, Zap } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import { routeLabel } from './format'
import { ReplayById } from './ReplayView'
import { Badge, Empty, ErrorAlert, MethodBadge, PageHead, Panel, ReplayBadge, VisibilityBadge } from './ui'

type Step = {
  kind: 'user' | 'assistant' | 'search' | 'load' | 'action' | 'declined' | 'blocked' | 'error'
  text: string
  action_id: string | null
  outcome: string | null
  status: string | null
  replay_id: string | null
  check: string | null
  route: string | null
}
type Pending = {
  call_id: string
  action_id: string
  name: string
  effect: string
  visibility: string
  method: string
  path: string
  inputs: Record<string, unknown>
  refs: Ref[]
}
type Ref = { field: string; id: string; name: string | null; warning: string | null }
type ChatView = { id: string; product: string; model: string; loaded: string[]; steps: Step[]; pending: Pending[] }

const SUGGESTIONS = ['Which lists do I have, and how many contacts?', 'What permissions and limits does my account have?']

function ActionStep({ step, product }: { step: Step; product: string }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="toolcall">
      <div className="line">
        <Zap size={14} />
        <code>{step.action_id}</code>
        <Badge tone={step.route === 'private' ? 'primary' : 'neutral'} title={step.route === 'private' ? 'Private action: the web app API with your session' : 'Public API with your API key'}>
          {step.route === 'private' ? 'private · ' : 'public · '}
          {routeLabel(step.route ?? '')}
        </Badge>
        {step.status && <ReplayBadge status={step.status} />}
        <span className="muted small grow">{step.text}</span>
        {step.replay_id && (
          <button type="button" className="btn link small" onClick={() => setOpen(!open)} aria-expanded={open}>
            {open ? 'Hide evidence' : 'Show evidence'}
          </button>
        )}
      </div>
      {step.check && (
        <div className="line small muted">
          <ShieldCheck size={14} /> Check: {step.check}
        </div>
      )}
      {open && step.replay_id && (
        <div className="body">
          <ReplayById product={product} id={step.replay_id} />
        </div>
      )}
    </div>
  )
}

function StepView({ step, product }: { step: Step; product: string }) {
  switch (step.kind) {
    case 'user':
      return (
        <div className="msg user">
          <span className="avatar">
            <User size={16} />
          </span>
          <div className="bubble">{step.text}</div>
        </div>
      )
    case 'assistant':
      return (
        <div className="msg">
          <span className="avatar">
            <Bot size={16} />
          </span>
          <div className="bubble">{step.text}</div>
        </div>
      )
    case 'search':
      return (
        <div className="toolcall">
          <div className="line">
            <Search size={14} /> <span className="muted">Searched the catalog:</span> {step.text}
          </div>
        </div>
      )
    case 'load':
      return (
        <div className="toolcall">
          <div className="line">
            <Wrench size={14} /> <span className="muted">Loaded tools:</span> <span className="small wrap-any">{step.text}</span>
          </div>
        </div>
      )
    case 'declined':
      return (
        <div className="toolcall declined">
          <div className="line">
            <Hand size={14} /> <code>{step.action_id}</code> not run: {step.text}
          </div>
        </div>
      )
    case 'blocked':
      return (
        <div className="toolcall blocked">
          <div className="line">
            <ShieldAlert size={14} /> <code>{step.action_id}</code> sent back to the agent: {step.text}
          </div>
        </div>
      )
    case 'error':
      return (
        <div className="toolcall error">
          <div className="line">
            <CircleX size={14} /> {step.text}
          </div>
        </div>
      )
    case 'action':
      return <ActionStep step={step} product={product} />
  }
}

export default function Chat({ ws }: { ws: Workspace }) {
  const product = ws.version?.product ?? null
  const [chat, setChat] = useState<ChatView | null>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [sending, setSending] = useState<string | null>(null) // shown at once, before the agent answers
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    void end.current?.scrollIntoView({ block: 'nearest' })
  }, [chat, sending, busy])

  async function call(work: () => Promise<ChatView>) {
    setBusy(true)
    setError(null)
    try {
      setChat(await work())
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
      setSending(null)
    }
  }

  const start = () => call(() => api<ChatView>('/api/chats', { method: 'POST', body: JSON.stringify({ product }) }))

  function send(event: FormEvent) {
    event.preventDefault()
    if (!chat || !text.trim()) return
    const message = text
    setText('')
    setSending(message)
    void call(() => api<ChatView>(`/api/chats/${chat.id}/messages`, { method: 'POST', body: JSON.stringify({ text: message }) }))
  }

  function confirm(approve: boolean) {
    if (!chat) return
    void call(() => api<ChatView>(`/api/chats/${chat.id}/confirm`, { method: 'POST', body: JSON.stringify({ approve }) }))
  }

  const actions = chat?.steps.filter((s) => s.kind === 'action') ?? []

  return (
    <>
      <PageHead
        title="Agent Chat"
        text="Each new chat is a fresh agent that knows only the catalog. Reads run at once; anything that changes data waits for your approval."
        actions={
          <button type="button" className="btn primary" onClick={() => void start()} disabled={busy || !product}>
            <Plus size={16} /> New chat
          </button>
        }
      />
      <ErrorAlert error={error} />
      <div className="chat-layout">
        <section className="panel chat-main" aria-label="Conversation">
          {!chat ? (
            <Empty title={product ? 'Start a fresh agent' : 'No catalog yet'} icon={<MessageSquare size={28} />}>
              {product ? (
                <>
                  <span>The agent searches the catalog, loads actions as tools and runs them over HTTP with your account.</span>
                  <button type="button" className="btn primary" onClick={() => void start()} disabled={busy}>
                    <Plus size={16} /> New chat
                  </button>
                </>
              ) : (
                <span>Run a discovery first.</span>
              )}
            </Empty>
          ) : (
            <>
              <div className="chat-scroll" aria-live="polite">
                {chat.steps.length === 0 && !sending && (
                  <div className="stack tight muted">
                    <span>Ask for something in the product. Examples:</span>
                    <div className="row">
                      {SUGGESTIONS.map((s) => (
                        <button key={s} type="button" className="btn sm" onClick={() => setText(s)}>
                          {s}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                {chat.steps.map((step, i) => (
                  <StepView key={i} step={step} product={chat.product} />
                ))}
                {chat.pending.length > 0 && (
                  <div className="approve" role="alertdialog" aria-label="Approval needed">
                    <strong>
                      Approve {chat.pending.length === 1 ? 'this action' : `these ${chat.pending.length} actions`}? They change data in your
                      account.
                    </strong>
                    {chat.pending.map((p) => (
                      <div key={p.call_id} className="stack tight">
                        <div className="row">
                          <VisibilityBadge value={p.visibility} />
                          <strong>{p.name}</strong>
                          <span className="endpoint">
                            <MethodBadge method={p.method} />
                            <span className="wrap-any">{p.path}</span>
                          </span>
                        </div>
                        {p.refs.length > 0 && (
                          <ul className="refs">
                            {p.refs.map((r) => (
                              <li key={`${r.field}:${r.id}`} className={r.warning ? 'warn' : undefined}>
                                <code>
                                  {r.field} {r.id}
                                </code>{' '}
                                = {r.name ? <strong>{r.name}</strong> : <span className="muted">no name read</span>}
                                {r.warning && <div className="small">{r.warning}</div>}
                              </li>
                            ))}
                          </ul>
                        )}
                        <pre>{JSON.stringify(p.inputs, null, 2)}</pre>
                      </div>
                    ))}
                    <div className="row">
                      <button type="button" className="btn primary" onClick={() => confirm(true)} disabled={busy}>
                        Approve and run
                      </button>
                      <button type="button" className="btn" onClick={() => confirm(false)} disabled={busy}>
                        Decline
                      </button>
                    </div>
                  </div>
                )}
                {sending && (
                  <div className="msg user">
                    <span className="avatar">
                      <User size={16} />
                    </span>
                    <div className="bubble">{sending}</div>
                  </div>
                )}
                {busy && (
                  <span className="working" role="status">
                    <LoaderCircle size={14} className="spin" /> The agent is working…
                  </span>
                )}
                <div ref={end} />
              </div>
              <form className="composer" onSubmit={send}>
                <input
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder={chat.pending.length ? 'Approve or decline first, or write to decline' : 'Ask the agent'}
                  disabled={busy}
                  aria-label="Message"
                />
                <button type="submit" className="btn primary" disabled={busy || !text.trim()}>
                  <Send size={16} /> Send
                </button>
              </form>
            </>
          )}
        </section>
        <aside className="stack">
          <Panel title="Session">
            {chat ? (
              <dl className="kv small">
                <dt>Product</dt>
                <dd>{chat.product}</dd>
                <dt>Model</dt>
                <dd>{chat.model}</dd>
                <dt>Actions run</dt>
                <dd>
                  {actions.length} ({actions.filter((a) => a.route === 'private').length} private, {actions.filter((a) => a.route !== 'private').length} public)
                </dd>
              </dl>
            ) : (
              <span className="muted small">No chat yet.</span>
            )}
          </Panel>
          <Panel title="Loaded tools">
            {chat && chat.loaded.length ? (
              <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
                {chat.loaded.map((t) => (
                  <li key={t}>
                    <code className="wrap-any">{t}</code>
                  </li>
                ))}
              </ul>
            ) : (
              <span className="muted small">The agent loads actions from the catalog when it needs them.</span>
            )}
          </Panel>
          <Panel title="Rules">
            <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
              <li>
                <Badge>public</Badge> actions use your API key; <Badge tone="primary">private</Badge> actions use the web app API with your session.
              </li>
              <li>Writes wait for Approve. A new message counts as decline.</li>
              <li>Every run is checked in the product when possible and saved as redacted evidence.</li>
            </ul>
          </Panel>
        </aside>
      </div>
    </>
  )
}
