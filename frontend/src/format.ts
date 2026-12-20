// Formatting helpers shared by the pages.

export const when = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString() : '—')

export function ago(iso: string | null | undefined): string {
  if (!iso) return '—'
  const s = Math.round((Date.now() - new Date(iso).getTime()) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return `${Math.floor(s / 86400)} d ago`
}

export function duration(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000))
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, '0')}s`
}

export const routeLabel = (route: string) => (route === 'private' ? 'web app session' : 'public API')

export const runTone = (s: 'queued' | 'running' | 'succeeded' | 'failed') => (s === 'succeeded' ? 'success' : s === 'failed' ? 'danger' : 'primary')

/** Spec URLs typed in one box: one per line, or separated by spaces or commas. */
export const splitUrls = (text: string) => text.split(/[\s,]+/).filter(Boolean)

/** A piece of an agent answer: plain, **bold** or `code` (the model writes a little Markdown). */
export type Span = { text: string; bold?: boolean; code?: boolean }

/**
 * Reads only **bold** and `code`, each closed on the same line; anything else stays as typed (a lone ** too).
 * It returns text pieces, not HTML, so React escapes them: an answer can never inject markup.
 */
export function inlineMarkdown(text: string): Span[] {
  const out: Span[] = []
  let bold = false
  let plain = ''
  const closes = (mark: string, from: number) => {
    const end = text.indexOf(mark, from)
    const line = text.indexOf('\n', from)
    return end > from && (line === -1 || end < line) ? end : -1
  }
  const flush = () => {
    if (plain) out.push(bold ? { text: plain, bold } : { text: plain })
    plain = ''
  }
  let i = 0
  while (i < text.length) {
    if (text[i] === '`') {
      const end = closes('`', i + 1)
      if (end !== -1) {
        flush()
        out.push(bold ? { text: text.slice(i + 1, end), code: true, bold } : { text: text.slice(i + 1, end), code: true })
        i = end + 1
        continue
      }
    }
    if (text.startsWith('**', i) && (bold || closes('**', i + 2) !== -1)) {
      flush()
      bold = !bold
      i += 2
      continue
    }
    plain += text[i]
    i += 1
  }
  flush()
  return out
}
