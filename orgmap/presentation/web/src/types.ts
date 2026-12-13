import type { icons, navigation } from './constants'
export type IconName = keyof typeof icons
export type Page = keyof typeof navigation
export type Config = { env: 'test' | 'prod'; backend: string }
export type Organization = { organization_id: string; name: string; key: string }
export type Resource<T> = { data?: T; error?: string; pending: boolean }
export type RunSummary = {
  run_id: string
  created_at: string
  finished_at: string | null
  status: string
  seed_count: number
}
export type RunPage = { items: RunSummary[]; next_cursor: string | null }
export type Scope = {
  org: Organization
  path: string
  run: string
  refresh: () => void
  visit: (page: Page) => void
}
export type Session = { org?: Organization; run?: string; page: Page }
export type Job = {
  job_id: string
  kind: string
  attempts: number
  max_attempts: number
  status: string
  error_code?: string
  trace_id?: string
}
export type Stage = {
  job_id: string
  stage: string
  attempt: number
  status: string
  updated_at: string
}
export type Run = Omit<RunSummary, 'seed_count'> & {
  jobs: Job[]
  stages: Stage[]
  seeds: string[]
  params: object
  versions: object
}
export type Round = {
  round: number
  stop_reason?: string
  accepted: string[]
  rejected: Record<string, string>
  candidates: unknown[]
  boundary_score: number
  drift_metric: number
}
export type Usage = {
  purpose: string
  model: string
  calls: number
  errors: number
  known_cost: number | null
  unpriced_calls: number
  input_tokens: number
  output_tokens: number
}
export type Finding = {
  pending: boolean
  finding_id: string
  author: string
  person_id: string | null
  created_at: string
  kind: string
  body: string
  reply_to?: string
}
export type Operation = {
  id: string
  name: string
  type?: string
  parent_span_id?: string
  start_time: string
  duration: number | null
  usage: Record<string, number> | null
  total_estimated_cost: number | null
}
export type TracePage = { items: Operation[]; root: Operation | null; next_page: number | null }
