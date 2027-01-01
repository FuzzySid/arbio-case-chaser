import { AlertTriangle, CheckCircle2, Circle, Clock3, Hourglass, MessageSquare, Wrench } from 'lucide-react'
import { berlinTime, dueLabel, STATUS_LABELS, teamLabel, type CaseView, type Priority } from '../lib/cases'

const PRIORITY_STYLES: Record<Priority, string> = {
  urgent: 'bg-alert text-white',
  high: 'bg-alert/15 text-alert',
  medium: 'bg-warn/15 text-warn',
  low: 'bg-border/60 text-muted',
}

export default function CaseCard({ item }: { item: CaseView }) {
  const overdue = item.is_overdue
  const closed = item.status === 'closed'
  const now = new Date(item.as_of).getTime()
  const openActions = item.actions.filter(a => a.done_at === null).sort((a, b) => a.due_at.localeCompare(b.due_at))
  const doneCount = item.actions.length - openActions.length
  const checks = [
    { label: 'Fix confirmed', done: !item.close_blockers.includes('Fix not confirmed') },
    { label: 'Guest told about the fix', done: !item.close_blockers.includes('Guest not told about the fix') },
  ]
  return <article className={`rounded-lg border bg-white shadow-card ${overdue ? 'border-alert' : closed ? 'border-success' : 'border-border'}`}>
    <header className="flex flex-wrap items-start justify-between gap-4 border-b border-border px-6 py-5">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <span className={`rounded px-2 py-0.5 text-xs font-semibold uppercase tracking-wide ${PRIORITY_STYLES[item.priority]}`}>{item.priority}</span>
          <span className={`rounded px-2 py-0.5 text-xs font-semibold ${closed ? 'bg-success/15 text-success' : 'bg-base text-muted'}`}>{STATUS_LABELS[item.status]}</span>
          {item.waiting_on && <span className="flex items-center gap-1 rounded bg-warn/15 px-2 py-0.5 text-xs font-semibold text-warn"><Hourglass size={12}/>Waiting on {teamLabel(item.waiting_on)}</span>}
          {item.flags.map(flag => <span key={flag} className="flex items-center gap-1 rounded bg-alert/10 px-2 py-0.5 text-xs font-semibold text-alert"><AlertTriangle size={12}/>{flag}</span>)}
        </div>
        <h2 className="mt-2 font-display text-xl font-semibold">{item.unit_name} · {item.guest_name}</h2>
        <p className="mt-1 text-xs text-muted">{item.unit_id} · {item.reservation_id} · opened {berlinTime(item.opened_at, true)}</p>
      </div>
      <div className={`rounded-lg px-4 py-3 text-right ${overdue ? 'bg-alert/10 text-alert' : closed ? 'bg-success/10 text-success' : 'bg-base'}`}>
        <div className="flex items-center justify-end gap-1.5 text-sm font-semibold"><Clock3 size={15}/>{dueLabel(item)}</div>
        {!closed && item.next_team && <div className="mt-0.5 text-xs text-muted">Next deadline {berlinTime(item.due_at, true)}</div>}
        {closed && item.closed_at && <div className="mt-0.5 text-xs text-muted">{berlinTime(item.closed_at, true)}</div>}
      </div>
    </header>
    <div className="px-6 py-5">
      <p className="text-sm leading-6">{item.summary}</p>
      <div className="mt-5 grid gap-3 md:grid-cols-2">
        <div className="rounded-lg bg-base p-4"><div className="eyebrow"><Wrench size={13}/>Owns the fix</div><b className="mt-1 block text-sm">{teamLabel(item.owning_team)}</b></div>
        <div className="rounded-lg bg-base p-4"><div className="eyebrow"><MessageSquare size={13}/>Talks to the guest</div><b className="mt-1 block text-sm">{teamLabel(item.guest_team)}</b>{item.last_guest_update_at && <span className="text-xs text-muted">Last update to guest {berlinTime(item.last_guest_update_at, true)}</span>}</div>
      </div>
      {!closed && item.next_team && <div className="mt-3 rounded-lg border border-ink/10 bg-accent/40 p-4"><div className="eyebrow text-ink">Next step · {teamLabel(item.next_team)}</div><p className="mt-1 text-sm font-medium">{item.next_step}</p></div>}

      {item.actions.length > 0 && <div className="mt-5">
        <div className="eyebrow mb-2">Who still has to act ({openActions.length} open{doneCount ? `, ${doneCount} done` : ''})</div>
        {openActions.length === 0 && <p className="text-sm text-muted">Nothing open.</p>}
        <ul className="divide-y divide-border rounded-lg border border-border">
          {openActions.map((action, index) => {
            const late = action.overdue_flagged || now > new Date(action.due_at).getTime()
            return <li key={`${action.id}-${index}`} className="flex items-center justify-between gap-4 px-4 py-3 text-sm">
              <span><b className="block text-xs text-muted">{teamLabel(action.team)}</b>{action.text}</span>
              <span className={`shrink-0 text-xs font-semibold ${late ? 'text-alert' : 'text-muted'}`}>{late ? 'Overdue · ' : 'Due '}{berlinTime(action.due_at, true)}</span>
            </li>
          })}
        </ul>
      </div>}
    </div>
    <footer className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-border px-6 py-4 text-sm">
      <span className="eyebrow">Can close when</span>
      {checks.map(check => <span key={check.label} className={`flex items-center gap-1.5 ${check.done ? 'text-success' : 'text-muted'}`}>
        {check.done ? <CheckCircle2 size={16}/> : <Circle size={16}/>}{check.label}
      </span>)}
    </footer>
  </article>
}
