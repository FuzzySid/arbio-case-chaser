const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')

// Static mode (VITE_STATIC=1): no backend. Every API route is answered from demo-data.json,
// which backend/app/export_static.py generates from the real scenario and real Claude drafts.
export const IS_STATIC = import.meta.env.VITE_STATIC === '1'

type DemoData = {
  cases: unknown
  replay: unknown
  inbox: unknown
  drafts: Record<string, unknown>
  approvals: Record<string, unknown>
  cost: Record<string, unknown>
}
let demoData: Promise<DemoData> | null = null
function loadDemoData(): Promise<DemoData> {
  demoData ??= fetch(`${import.meta.env.BASE_URL}demo-data.json`).then(response => {
    if (!response.ok) throw new Error('Could not load the demo data')
    return response.json() as Promise<DemoData>
  })
  return demoData
}

const reply = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
const byInstant = (table: Record<string, unknown>, at: string) =>
  Object.entries(table).find(([key]) => new Date(key).getTime() === new Date(at).getTime())?.[1]

async function staticFetch(path: string, init?: RequestInit): Promise<Response> {
  const demo = await loadDemoData()
  const url = new URL(path, 'http://static.invalid')
  const body = init?.body ? JSON.parse(String(init.body)) as { at?: string } : {}
  const method = init?.method ?? 'GET'

  if (method === 'GET' && url.pathname === '/api/cases') return reply(demo.cases)
  if (method === 'GET' && url.pathname === '/api/replay/s01') return reply(demo.replay)
  if (method === 'GET' && url.pathname === '/api/inbox/s01') return reply(demo.inbox)
  if (method === 'GET' && url.pathname === '/api/cost/summary') return reply(demo.cost[url.searchParams.get('tier') ?? 'mid'] ?? demo.cost.mid)
  if (method === 'POST' && url.pathname === '/api/inbox/s01/draft' && body.at) {
    const draft = byInstant(demo.drafts, body.at)
    return draft ? reply(draft) : reply({ detail: 'No guest message at that time' }, 404)
  }
  if (method === 'POST' && url.pathname === '/api/inbox/s01/approve' && body.at) {
    const approval = byInstant(demo.approvals, body.at)
    return approval ? reply(approval) : reply({ detail: 'No guest message at that time' }, 404)
  }
  return reply({ detail: 'Not available in the static demo' }, 404)
}

export function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  if (IS_STATIC) return staticFetch(path, init)
  return fetch(`${API_BASE_URL}${path}`, init)
}
