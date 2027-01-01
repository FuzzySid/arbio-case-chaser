import { apiFetch } from './api'

export type Priority = 'urgent' | 'high' | 'medium' | 'low'
export type CaseStatus = 'open' | 'waiting' | 'fix_confirmed' | 'closed'

export type CaseAction = {
  id: string
  team: string
  text: string
  due_at: string
  opened_at: string
  done_at: string | null
  overdue_flagged: boolean
}

export type CaseView = {
  id: string
  unit_id: string
  unit_name: string
  reservation_id: string
  guest_name: string
  summary: string
  priority: Priority
  owning_team: string
  guest_team: string
  status: CaseStatus
  next_step: string
  next_team: string | null
  waiting_on: string | null
  flags: string[]
  actions: CaseAction[]
  first_guest_update_at: string | null
  last_guest_update_at: string | null
  opened_at: string
  due_at: string
  fix_confirmed_at: string | null
  guest_informed_at: string | null
  closed_at: string | null
  is_overdue: boolean
  close_blockers: string[]
  as_of: string
}

export async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(body?.detail ?? 'The request could not be completed')
  }
  return response.json() as Promise<T>
}

export async function fetchCases(): Promise<CaseView[]> {
  return readJson<CaseView[]>(await apiFetch('/api/cases'))
}

export type StepSource = 'data' | 'situation' | 'team' | 'assumed' | 'system'
export type ReplayStep = {
  at: string
  source: StepSource
  kind: string
  by: string
  text: string
  effects: string[]
  case: CaseView
  metrics: {
    first_guest_update_minutes: number | null
    overdue_caught: number
    close_attempts_blocked: number
    closed_before_fix_confirmed: number
  }
}
export type Replay = { scenario: string; title: string; snapshot_at: string; steps: ReplayStep[] }

export async function fetchReplay(scenario: string): Promise<Replay> {
  return readJson<Replay>(await apiFetch(`/api/replay/${encodeURIComponent(scenario)}`))
}

const TEAM_LABELS: Record<string, string> = {
  guest_comm_de_at: 'Guest Communication',
  property_management_de: 'Property Management Berlin',
  property_management_at: 'Property Management Vienna',
  guest_experience: 'Guest Experience',
  central_ops: 'Central Ops',
  finops: 'FinOps',
}
export const teamLabel = (team: string) => TEAM_LABELS[team] ?? team

export const STATUS_LABELS: Record<CaseStatus, string> = {
  open: 'Open', waiting: 'Waiting', fix_confirmed: 'Fix confirmed', closed: 'Closed',
}

// The data pack lives in Berlin time; show every time there, whatever the viewer's zone.
export function berlinTime(value: string, withDay = false) {
  return new Date(value).toLocaleString('en-GB', {
    timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit',
    ...(withDay ? { weekday: 'short', day: 'numeric', month: 'short' } : {}),
  })
}

export function formatDuration(ms: number) {
  const minutes = Math.round(Math.abs(ms) / 60000)
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest ? `${hours} h ${rest} min` : `${hours} h`
}

export function dueLabel(item: Pick<CaseView, 'due_at' | 'as_of' | 'status' | 'next_team' | 'is_overdue'> & { actions?: CaseAction[] }) {
  if (item.status === 'closed') return 'Closed'
  if (item.actions?.length && item.next_team === null) return 'Nothing open'
  const diff = new Date(item.due_at).getTime() - new Date(item.as_of).getTime()
  if (diff >= 0 && !item.is_overdue) return `Due in ${formatDuration(diff)}`
  return diff < 0 ? `Overdue by ${formatDuration(diff)}` : 'Overdue'
}
