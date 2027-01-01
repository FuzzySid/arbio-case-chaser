import { apiFetch } from './api'
import { readJson, type CaseView } from './cases'

export type InboxMessage = {
  at: string
  sender: 'guest' | 'auto' | 'team'
  name: string
  text: string
  source: 'data' | 'situation' | 'team' | 'assumed' | 'system'
}
export type Moment = { at: string; text: string; case: CaseView }
export type Inbox = {
  guest_name: string
  unit_name: string
  channel: string
  language: string
  facts: string[]
  messages: InboxMessage[]
  moments: Moment[]
}
export type Draft = {
  at: string
  facts: string[]
  draft_reply: string | null
  detected_language: string
  confidence: 'high' | 'needs_human'
  reason_if_needs_human: string | null
  category: string | null
}
export type Approval = { sent_at: string; effects: string[]; case: CaseView }

const json = (body: unknown): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export async function fetchInbox(): Promise<Inbox> {
  return readJson<Inbox>(await apiFetch('/api/inbox/s01'))
}
export async function fetchDraft(at: string): Promise<Draft> {
  return readJson<Draft>(await apiFetch('/api/inbox/s01/draft', json({ at })))
}
export async function approveReply(at: string, text: string): Promise<Approval> {
  return readJson<Approval>(await apiFetch('/api/inbox/s01/approve', json({ at, text })))
}
