export const api = '/api/v1/'
export const refreshMs = 15000
export const statuses = ['queued', 'running', 'paused', 'completed', 'failed', 'cancelled']
export const icons = {
  runs: 'M3 5h18v5H3zM3 14h18v5H3zM6 7.5h1m-1 9h1',
  org: 'M3 21h18M5 21V4l10-2v19M15 9h4v12M8 7h1m2 0h1M8 11h1m2 0h1M8 15h1m2 0h1',
  tree: 'M9 3h6v5H9zM2 16h6v5H2zM16 16h6v5h-6zM12 8v4M5 16v-4h14v4',
  seeds: 'M12 22v-8C12 6 20 5 22 5c0 5-3 10-10 10C4 15 2 10 2 6c5 0 9 2 10 8',
  monitor: 'M3 4h18v13H3zM8 21h8m-4-4v4M5 11h3l2-4 3 7 2-4h4',
  flags: 'M5 22V4c4-5 10 5 15 0v10c-6 5-10-5-15 0',
  evidence: 'M4 3h12v8M4 3v18h8M7 7h6M7 11h3M20 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0m-1 3 3 3',
  board: 'M3 4h18v13H9l-6 4zM7 9h10m-10 4h6',
  traces: 'M4 7h4v10H4zM10 4h4v8h-4zM16 9h4v11h-4z',
  ratings: 'M12 2l3 7 7 .5-5.5 5 1.5 7L12 18l-6 3.5 1.5-7-5.5-5L9 9z',
  versions:
    'M6 8a3 3 0 1 0 0-6 3 3 0 1 0 0 6ZM6 8v8m0 0a3 3 0 1 0 0 6 3 3 0 1 0 0-6Zm0 0c0-5 12-1 12-8m0 0a3 3 0 1 0 0-6 3 3 0 1 0 0 6Z',
  collapse: 'M4 4v16M20 12H8m5-5-5 5 5 5',
  menu: 'M3 6h18M3 12h18M3 18h18',
  check: 'M4 12l5 5L20 6',
  plus: 'M12 4v16M4 12h16',
  close: 'M5 5l14 14M5 19 19 5',
  down: 'M6 9l6 6 6-6',
  right: 'M9 6l6 6-6 6',
  swap: 'M7 9l5-5 5 5M7 15l5 5 5-5',
  search: 'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0Zm-2 5.5 5 5',
  filter: 'M3 8h4m5 0h9M3 16h10m5 0h3M7 6h5v4H7zM13 14h5v4h-5z',
  refresh: 'M21 4v6h-6M3 20v-6h6M4 9a8.5 8.5 0 0 1 16-2l1 3M3 14l1 3a8.5 8.5 0 0 0 16-2',
  database: 'M3 6c0-5 18-5 18 0s-18 5-18 0v12c0 5 18 5 18 0V6M3 12c0 5 18 5 18 0',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9a3 3 0 1 1 4 3q-1 .4-1 2m0 3h.01',
  test: 'M9 3h6m-5 0v7l-6 9q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  minus: 'M5 12h14',
  fit: 'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6',
}
export const navigation = {
  runs: ['Runs', 'Browse run history and review results for your organization.'],
  org: ['Organizations', 'Choose an active organization to browse its runs.'],
  versions: ['Versions', 'Compare revisions and manage active versions.'],
  monitor: ['Run monitor', 'Follow stages, expansion decisions, and usage.'],
  tree: ['Organization tree', 'Explore reporting lines and review the evidence for each person.'],
  seeds: ['Seed changes', 'Review removed seeds and newly identified members.'],
  flags: ['Flags', 'Inspect placement conflicts and unresolved facts.'],
  evidence: ['Evidence', 'Inspect mentions, claims, findings and the sources behind each decision.'],
  board: ['Message board', 'Read findings from the research agents.'],
  traces: ['Traces', 'Inspect stages, agent activity, tool calls, and model usage.'],
  ratings: ['Ratings', 'Review feedback and scores for the selected run.'],
} as const
export const workspacePages = ['runs', 'org', 'versions'] as const
export const reviewPages = [
  'monitor',
  'tree',
  'seeds',
  'flags',
  'evidence',
  'board',
  'traces',
  'ratings',
] as const
export const reports = [
  ['sources', 'Data sources'],
  ['sync/status', 'Sync checkpoints'],
  ['query-batches', 'Query batches'],
  ['accounts', 'Account coverage'],
  ['extraction-queue', 'Extraction queue'],
  ['verification/metrics', 'Verification metrics'],
  ['tools', 'Agent tools'],
] as const
export const reportLimit = 50
export const boardLimit = 50
export const chartSize = { page: 50, levels: 3, width: 208, height: 96, duration: 180 }
export const questions = [
  'identity',
  'relation_to_unit',
  'unit',
  'function',
  'level',
  'manager',
  'works_on',
]
export const versionKinds = ['prompt', 'skill', 'config', 'catalog']
export const sourceKinds = ['communication', 'transcript'] as const
export const sourceAdapters = ['http', 'file']

export const evidenceSearchLimit = 256
export const evidenceSets = {
  saved: 'Published mentions',
  claims: 'Claims and grades',
  findings: 'Findings',
  verdicts: 'Verdicts',
  investigations: 'Subagent investigations',
  work: 'Work queue',
  mentions: 'Live mentions',
  candidates: 'Candidate matches',
  entities: 'Identity decisions',
  people: 'People and accounts',
  raw_claims: 'Raw claims',
  conversations: 'Conversations',
  segments: 'Transcript segments',
  acts: 'Dialogue acts',
  communities: 'Communities',
  edges: 'Communication edges',
  metrics: 'Graph metrics',
  tools: 'Tool calls',
  calls: 'Model calls',
} as const
