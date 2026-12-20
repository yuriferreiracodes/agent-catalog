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
