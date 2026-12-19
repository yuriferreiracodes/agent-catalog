import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api, errorText } from './api'
import { ReplayById } from './ReplayView'

type Step = {
  kind: 'user' | 'assistant' | 'search' | 'load' | 'action' | 'declined' | 'error'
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
}
type ChatView = { id: string; product: string; model: string; loaded: string[]; steps: Step[]; pending: Pending[] }

const EXAMPLE = 'Create a contact for Eduardo (eduardo@example.com) and add him to the Newsletter list'

function StepLine({ step, product }: { step: Step; product: string }) {
  const [open, setOpen] = useState(false)
  switch (step.kind) {
    case 'user':
      return <p className="bubble user">{step.text}</p>
    case 'assistant':
      return <p className="bubble">{step.text}</p>
    case 'search':
      return <p className="tool muted">🔎 search: {step.text}</p>
    case 'load':
      return <p className="tool muted">🧰 tools loaded: {step.text}</p>
    case 'declined':
      return <p className="tool bad">✋ {step.action_id}: not run ({step.text})</p>
    case 'error':
      return <p className="tool bad">⚠ {step.text}</p>
    case 'action':
      return (
        <div className="tool">
          <span className={step.status === 'passed' ? 'good' : step.status === 'unverified' ? 'muted' : 'bad'}>
            ▶ {step.action_id}
          </span>{' '}
          <span className="muted">
            via {step.route}: {step.text} → {step.status}
          </span>
          {step.check && <span className="muted"> · check: {step.check}</span>}
          {step.replay_id && (
            <>
              {' '}
              ·{' '}
              <button type="button" className="link" onClick={() => setOpen(!open)}>
                {open ? 'hide result' : 'show result'}
              </button>
            </>
          )}
          {open && step.replay_id && <ReplayById product={product} id={step.replay_id} />}
        </div>
      )
  }
}

export default function Chat({ product }: { product: string | null }) {
  const [chat, setChat] = useState<ChatView | null>(null)
  const [text, setText] = useState(EXAMPLE)
  const [busy, setBusy] = useState(false)
  const [sending, setSending] = useState<string | null>(null) // shown at once, before the agent answers
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    void end.current?.scrollIntoView({ block: 'nearest' })
  }, [chat, sending])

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

  return (
    <section className="card">
      <h2>Chat agent</h2>
      <p className="muted">
        A new chat is a <strong>fresh agent</strong>: it knows only the catalog. It searches actions, loads them as tools and
        runs them over HTTP with your connected account. Reads run at once; anything that changes data waits for your
        approval. Every run is checked in the product and saved as evidence.
      </p>
      <div className="row">
        <button type="button" onClick={() => void start()} disabled={busy || !product}>
          New chat (fresh agent)
        </button>
        {chat && (
          <span className="muted">
            {chat.product} · {chat.model} · tools: {chat.loaded.length ? chat.loaded.join(', ') : 'none yet'}
          </span>
        )}
        {!product && !error && <span className="muted">no catalog yet</span>}
      </div>
      {chat && (
        <div className="chat stack">
          {chat.steps.map((step, i) => (
            <StepLine key={i} step={step} product={chat.product} />
          ))}
          {chat.pending.length > 0 && (
            <div className="approve stack">
              <strong>Approve {chat.pending.length === 1 ? 'this action' : `these ${chat.pending.length} actions`}? They change data.</strong>
              {chat.pending.map((p) => (
                <div key={p.call_id}>
                  <span className={`tag ${p.visibility}`}>{p.visibility}</span> {p.name}{' '}
                  <code className="muted">
                    {p.method} {p.path}
                  </code>
                  <pre>{JSON.stringify(p.inputs, null, 2)}</pre>
                </div>
              ))}
              <div className="row">
                <button onClick={() => confirm(true)} disabled={busy}>
                  Approve and run
                </button>
                <button type="button" onClick={() => confirm(false)} disabled={busy}>
                  Decline
                </button>
              </div>
            </div>
          )}
          {sending && <p className="bubble user">{sending}</p>}
          {busy && <p className="muted working">The agent is working…</p>}
          <div ref={end} />
          <form className="row" onSubmit={send}>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask the agent" disabled={busy} />
            <button disabled={busy || !text.trim()}>Send</button>
          </form>
        </div>
      )}
      {error && <p className="bad">{error}</p>}
    </section>
  )
}
