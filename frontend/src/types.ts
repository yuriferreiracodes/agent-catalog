// Shapes of the backend's answers (see the API table in the README).

export type Visibility = 'public' | 'private' | 'both'
export type ReplayStatus = 'not_run' | 'passed' | 'failed' | 'unverified'

export type RunEvent = { at: string; stage: string; message: string; data?: Record<string, unknown> }
export type Run = {
  id: string
  kind: 'public' | 'private'
  origin: string | null
  product_url: string
  created_at: string
  started_at: string | null
  finished_at: string | null
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  events?: RunEvent[]
  error: string | null
  result: {
    product: string
    version: number
    new_version: boolean
    counts: Record<string, number>
    private_found?: number | null
    same_as_public?: number | null
    noise_skipped?: number | null
    named_by?: string | null
    verification_ok?: boolean | null
    coverage_percent?: number | null
  } | null
}

export type CatalogVersion = {
  product: string
  version: number
  created_at: string
  source: string
  counts: Record<string, number>
  meta: { product_url: string; spec_sources: string[] }
}

export type ActionSummary = {
  id: string
  name: string
  category: string
  visibility: Visibility
  effect: 'read' | 'write' | 'delete'
  method: string
  path: string
  replay: ReplayStatus
}

export type Parameter = { name: string; in: string; required: boolean; description: string; schema: Record<string, unknown> }
export type Action = ActionSummary & {
  description: string
  base_url: string
  auth: string[]
  parameters: Parameter[]
  request_body: { required: boolean; content_type: string; content: Record<string, unknown> } | null
  responses: Record<string, { description: string; content: Record<string, unknown> }>
  sources: { kind: string; ref: string; operation_id: string | null }[]
  replay_hints: Record<string, unknown>
  replay: { status: ReplayStatus; by_fresh_agent: boolean; evidence: string | null; verified_at: string | null; note: string }
}

export type Sample = {
  role: 'action' | 'check'
  request: { method: string; url: string; headers: Record<string, string>; body: unknown }
  response: { status: number; headers: Record<string, string>; body: unknown } | null
}
export type ReplayRecord = {
  id: string
  product: string
  action_id: string
  action_name: string
  visibility: Visibility
  effect: string
  route: 'public' | 'private'
  endpoint: string
  by_fresh_agent: boolean
  chat: string | null
  started_at: string
  duration_ms: number
  outcome: string
  message: string
  sent: boolean
  status: ReplayStatus
  schema_problems: string[]
  verification: {
    action_id: string
    reason: string
    expected_status: number | null
    expected_values: number
    passed: boolean
    message: string
    problems: string[]
    attempts: number
  } | null
  samples: Sample[]
}

export type Verification = {
  version: number
  created_at: string
  ok: boolean
  summary: {
    official_operations: number
    matched: number
    exact: number
    missing: number
    extra: number
    mismatches: number
    duplicate_errors: number
    coverage_percent: number
  }
  by_category: Record<string, { official: number; matched: number; exact: number; missing: number; coverage_percent: number }>
  sources: string[]
}

export type CheckInfo = { ok: boolean; status_code: number | null; detail: string; target: string; tested_at: string }
export type ConnectionStatus = {
  product: string
  api_key: { method_id: string; hint: string; source: string; test: CheckInfo } | null
  session: { cookie_names: string[]; header_names: string[]; expires_at: string; expired: boolean; test: CheckInfo } | null
  env_api_key_available: boolean
}

export type VerificationDetail = Verification & {
  mismatches: { action: string; where: string; detail: string }[]
  missing: string[]
  extra: string[]
  duplicates: { kind: string; key: string; action_ids: string[]; error: boolean }[]
  checked: Record<string, number>
  catalog: { actions: number; by_visibility: Record<string, number>; by_replay_status: Record<string, number> }
}
