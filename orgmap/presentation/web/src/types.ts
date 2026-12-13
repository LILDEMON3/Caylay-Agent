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
