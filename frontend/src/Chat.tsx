import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Bot, CircleX, Hand, ListChecks, ShieldAlert, LoaderCircle, MessageSquare, Plus, Search, Send, ShieldCheck, User, Wrench, Zap } from 'lucide-react'
import { api, errorText } from './api'
import type { Workspace } from './App'
import { inlineMarkdown, routeLabel } from './format'
import { ReplayById } from './ReplayView'
import { Badge, Empty, ErrorAlert, MethodBadge, PageHead, ReplayBadge, VisibilityBadge } from './ui'

/** The agent's words with its **bold** and `code` shown, not as raw marks (see inlineMarkdown). */
function Answer({ text }: { text: string }) {
  return (
    <>
      {inlineMarkdown(text).map((span, i) => {
        const piece = span.code ? <code>{span.text}</code> : span.text
        return span.bold ? <strong key={i}>{piece}</strong> : <span key={i}>{piece}</span>
      })}
    </>
  )
}

type Step = {
  kind: 'user' | 'assistant' | 'search' | 'load' | 'action' | 'plan' | 'declined' | 'blocked' | 'error'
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
  summary: string
  steps: string[]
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
          <div className="bubble">
            <Answer text={step.text} />
          </div>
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
    case 'plan':
      return (
        <div className="toolcall">
          <div className="line">
            <ListChecks size={14} /> <span className="muted">Plan approved:</span> {step.text}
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

  // the open chat survives a reload (it is saved on the server, with a pending approval if there is one)
  const saved = product ? `chat:${product}` : null
  useEffect(() => {
    const id = saved ? sessionStorage.getItem(saved) : null
    if (!id) return
    let stop = false
    api<ChatView>(`/api/chats/${id}`)
      .then((found) => !stop && setChat((current) => current ?? found))
      .catch(() => saved && sessionStorage.removeItem(saved)) // gone: start a new one
    return () => {
      stop = true
    }
  }, [saved])
  useEffect(() => {
    if (saved && chat) sessionStorage.setItem(saved, chat.id)
  }, [saved, chat])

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
        text="Each new chat is a fresh agent that knows only the catalog. Public actions use your API key, private actions the web app API with your session. Reads run at once; anything that changes data waits for your approval. Model key: OPENAI_API_KEY in the server .env file (the model is LLM_MODEL); it never reaches the browser."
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
              <div className="panel-head">
                <span className="row small" style={{ gap: 6 }}>
                  <Bot size={14} /> Fresh agent · <code>{chat.model}</code>
                </span>
                <span className="end muted small">
                  {actions.length} actions run ({actions.filter((a) => a.route === 'private').length} private,{' '}
                  {actions.filter((a) => a.route !== 'private').length} public)
                </span>
              </div>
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
                      {chat.pending.some((p) => p.steps.length > 0)
                        ? 'Approve this plan? Each change below runs once, one after the other, without asking again.'
                        : `Approve ${chat.pending.length === 1 ? 'this action' : `these ${chat.pending.length} actions`}? They change data in your account.`}
                    </strong>
                    {chat.pending
                      .filter((p) => p.steps.length > 0)
                      .map((p) => (
                        <div key={p.call_id} className="stack tight">
                          <ol className="plan">
                            {p.steps.map((s, i) => (
                              <li key={i}>{s}</li>
                            ))}
                          </ol>
                          {p.refs.some((r) => r.warning) && (
                            <ul className="refs">
                              {p.refs.map((r) => (
                                <li key={r.id} className="warn small">
                                  {r.warning}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      ))}
                    {chat.pending
                      .filter((p) => p.steps.length === 0)
                      .map((p) => (
                      <div key={p.call_id} className="stack tight">
                        <div className="row">
                          <VisibilityBadge value={p.visibility} />
                          <strong>{p.name}</strong>
                          <span className="endpoint">
                            <MethodBadge method={p.method} />
                            <span className="wrap-any">{p.path}</span>
                          </span>
                        </div>
                        {p.refs.some((r) => r.warning) && (
                          <ul className="refs">
                            {p.refs
                              .filter((r) => r.warning)
                              .map((r) => (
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
                        {p.summary && <div>{p.summary}</div>}
                        <details>
                          <summary className="small muted">Request details</summary>
                          <pre>{JSON.stringify(p.inputs, null, 2)}</pre>
                        </details>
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
      </div>
    </>
  )
}
