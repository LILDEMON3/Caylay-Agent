import type { icons, navigation } from './constants'
export type IconName = keyof typeof icons
export type Page = keyof typeof navigation
export type Config = { env: 'test' | 'prod'; backend: string }
export type Organization = { organization_id: string; name: string }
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
export type Person = {
  id: string
  parentId: string | null
  fields: Record<string, string>
  links: string[]
  confidence: string | null
  shadow: boolean
  partial: boolean
}
export type Citation = {
  conversation_id?: string | null
  conversation_start?: string | null
  start_offset_s?: number | null
  speaker_account?: string | null
  msg_id: string
  quote: string
  evidence_id: string
  score: number
  match: string
}
export type Fact = {
  question: string
  value: string
  confidence: string
  reasoning: string
  evidence: Citation[]
  trace_id: string | null
  verdict_id: string
  alternatives: string[]
  source: string
}
export type Change = { person_id: string; verdict: Fact; expansion_round: number | null }
export type Tree = {
  snapshot_id: string
  nodes: Person[]
  above: Person[]
  service: Person[]
  external: Person[]
  other_units: Record<string, Person[]>
  added_members: Change[]
  removed_seeds: Change[]
  unresolved_seeds: string[]
}
export type ChartDatum = { id: string; parentId?: string; person?: Person; label?: string }
export type ReviewScope = Scope & {
  tree: Tree
  people: Map<string, Person>
  inspect: (id: string) => void
  updated: () => void
}
export type Flag = { person_id: string; question: string; reason: string; detail?: string }
export type Card = { person_id: string; facts: Record<string, Fact>; unresolved: string[] }
export type Target = 'node' | 'edge' | 'verdict' | 'quote' | 'missing_person'
export type Rating = {
  rating_id: string
  target_type: Target
  target_id: string
  label: string
  comment: string
  created_at: string
  snapshot_id: string
}
export type Vocabulary = Record<string, { id: string; label: string; description: string }[]>
export type Segment = {
  msg_id: string
  speaker_account?: string
  speaker_side: string
  text: string
  conversation_id: string
}
export type Version = {
  version_id: string
  kind: string
  name: string
  body: string
  purpose: string
  active: boolean
  status: string
  diff: string
  created_at: string
  created_by: string
  metrics: object
}
export type VersionAction = {
  kind: string
  name: string
  version_id: string
  action: 'promote' | 'rollback'
}
