import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play, RotateCcw } from 'lucide-react'
import { berlinTime, fetchReplay, type ReplayStep, type StepSource } from '../lib/cases'
import CaseCard from './CaseCard'

const SOURCE_LABELS: Record<StepSource, { label: string; style: string }> = {
  data: { label: 'From the data', style: 'bg-base text-muted' },
  situation: { label: 'Situation event', style: 'bg-ink text-white' },
  team: { label: 'Team (demo path)', style: 'bg-success/15 text-success' },
  assumed: { label: 'Assumed', style: 'bg-warn/15 text-warn' },
  system: { label: 'Case Chaser', style: 'bg-accent text-ink' },
}
const PLAY_MS = 2500

function snapshotIndex(steps: ReplayStep[], snapshotAt: string) {
  const snapshot = new Date(snapshotAt).getTime()
  let index = 0
  steps.forEach((step, i) => { if (new Date(step.at).getTime() <= snapshot) index = i })
  return index
}

export default function ReplayView({ scenario = 's01', initialStep = null }: { scenario?: string; initialStep?: number | null }) {
  const { data, isPending, isError, error } = useQuery({ queryKey: ['replay', scenario], queryFn: () => fetchReplay(scenario), retry: false })
  const [index, setIndex] = useState<number | null>(initialStep)
  const [playing, setPlaying] = useState(false)
  const selectedRef = useRef<HTMLLIElement | null>(null)
  const listRef = useRef<HTMLOListElement | null>(null)
  const steps = data?.steps ?? []
  const start = data ? snapshotIndex(steps, data.snapshot_at) : 0
  const last = steps.length - 1
  const current = Math.min(index ?? start, Math.max(last, 0))

  useEffect(() => {
    if (!playing) return
    if (current >= last) { setPlaying(false); return }
    const timer = setTimeout(() => setIndex(current + 1), PLAY_MS)
    return () => clearTimeout(timer)
  }, [playing, current, last])
  // Keep the selected step in view inside the timeline, without scrolling the page.
  useEffect(() => {
    const list = listRef.current, item = selectedRef.current
    if (list && item) list.scrollTo({ top: item.offsetTop - list.clientHeight / 3, behavior: 'auto' })
  }, [current, data])

  if (isPending) return <div className="status-card">Loading replay…</div>
  if (isError) return <div className="status-card text-alert">{error instanceof Error ? error.message : 'Could not load the replay'}</div>

  const step = steps[current]
  const m = step.metrics
  const snapshot = new Date(data.snapshot_at).getTime()
  const metrics = [
    { label: 'First update to guest', value: m.first_guest_update_minutes === null ? '–' : `${m.first_guest_update_minutes} min`, note: 'after handover to the team' },
    { label: 'Overdue deadlines caught', value: String(m.overdue_caught), note: 'escalated to the on-call person' },
    { label: 'Early closes blocked', value: String(m.close_attempts_blocked), note: 'fix not confirmed or guest not told' },
    { label: 'Closed before the fix', value: String(m.closed_before_fix_confirmed), note: 'must stay at zero' },
  ]
  const go = (i: number) => { setPlaying(false); setIndex(Math.max(0, Math.min(last, i))) }

  return <div className="mx-auto max-w-[1400px]">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <div className="eyebrow">Situation {data.scenario} · replay of the day</div>
        <h1 className="page-title">{data.title}</h1>
        <p className="mt-1 text-sm text-muted">Step through what happens after the 10:00 snapshot and watch the case react. Step {current + 1} of {steps.length}.</p>
      </div>
      <div className="flex items-center gap-2">
        <button className="secondary-btn" onClick={() => go(start)} title="Back to the 10:00 snapshot"><RotateCcw size={15}/>10:00</button>
        <button className="icon-btn" onClick={() => go(current - 1)} disabled={current === 0} aria-label="Previous step"><ChevronLeft size={18}/></button>
        <button className="primary-btn min-w-[96px]" onClick={() => { if (current >= last) setIndex(start); setPlaying(p => !p) }}>{playing ? <><Pause size={15}/>Pause</> : <><Play size={15}/>Play</>}</button>
        <button className="icon-btn" onClick={() => go(current + 1)} disabled={current === last} aria-label="Next step"><ChevronRight size={18}/></button>
      </div>
    </div>

    <div className="mt-5 grid gap-3 md:grid-cols-4">
      {metrics.map(metric => <div key={metric.label} className="rounded-lg border border-border bg-white p-4">
        <div className="eyebrow">{metric.label}</div>
        <b className="mt-1 block font-display text-2xl">{metric.value}</b>
        <span className="text-xs text-muted">{metric.note}</span>
      </div>)}
    </div>

    <div className="mt-5 grid items-start gap-5 lg:grid-cols-[400px_minmax(0,1fr)]">
      <ol ref={listRef} className="relative max-h-[calc(100dvh-16rem)] overflow-auto rounded-lg border border-border bg-white">
        {steps.map((s, i) => {
          const source = SOURCE_LABELS[s.source]
          const future = i > current
          const firstAfterSnapshot = i > 0 && new Date(steps[i - 1].at).getTime() <= snapshot && new Date(s.at).getTime() > snapshot
          return <li key={i} ref={i === current ? selectedRef : null}>
            {firstAfterSnapshot && <div className="border-y border-dashed border-ink/30 bg-base px-4 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted">10:00 snapshot · the data pack ends here</div>}
            <button onClick={() => go(i)} className={`block w-full border-l-4 px-4 py-3 text-left transition ${i === current ? 'border-l-ink bg-accent/30' : 'border-l-transparent hover:bg-base'} ${future ? 'opacity-45' : ''}`}>
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold">{berlinTime(s.at, true)}</span>
                <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${source.style}`}>{source.label}</span>
              </div>
              <div className="mt-1 text-xs text-muted">{s.by}</div>
              <p className={`mt-0.5 text-sm ${i === current ? '' : 'line-clamp-2'}`}>{s.text}</p>
              {i === current && s.effects.length > 0 && <ul className="mt-2 space-y-1 border-t border-ink/10 pt-2">
                {s.effects.map((effect, j) => <li key={j} className={`text-xs ${effect.startsWith('Blocked') || effect.startsWith('Overdue') ? 'font-semibold text-alert' : 'text-ink/80'}`}>→ {effect}</li>)}
              </ul>}
            </button>
          </li>
        })}
      </ol>
      <div>
        <div className="eyebrow mb-2">The case right after this step · {berlinTime(step.at, true)}</div>
        <CaseCard item={step.case}/>
      </div>
    </div>
  </div>
}
