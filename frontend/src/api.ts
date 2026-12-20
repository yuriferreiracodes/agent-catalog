// Small fetch helpers for the backend (/api is proxied by Vite).

export class ApiError extends Error {}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'content-type': 'application/json', ...init?.headers },
  })
  if (response.status === 204) return undefined as T
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = (body as { detail?: unknown } | null)?.detail
    throw new ApiError(typeof detail === 'string' ? detail : `request failed (${response.status})`)
  }
  return body as T
}

export function errorText(e: unknown): string {
  return e instanceof Error ? e.message : String(e)
}

/** Every item of a list route, page by page (`limit` + `offset`): a big list is not cut at one page. */
export async function allPages<T>(path: string, page: number): Promise<T[]> {
  const found: T[] = []
  const join = path.includes('?') ? '&' : '?'
  for (let offset = 0; ; offset += page) {
    const batch = await api<T[]>(`${path}${join}limit=${page}&offset=${offset}`)
    found.push(...batch)
    if (batch.length < page) return found
  }
}

/** Every action of a catalog. */
export const allActions = <T>(product: string, page = 500) => allPages<T>(`/api/catalogs/${product}/actions`, page)
