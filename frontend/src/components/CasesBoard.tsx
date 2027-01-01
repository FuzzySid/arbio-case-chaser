import { useQuery } from '@tanstack/react-query'
import { Play } from 'lucide-react'
import { berlinTime, fetchCases } from '../lib/cases'
import CaseCard from './CaseCard'

export default function CasesBoard({ onReplay }: { onReplay: () => void }) {
  const { data, isPending, isError, error } = useQuery({ queryKey: ['cases'], queryFn: fetchCases, retry: false })
  const cases = data ?? []
  const asOf = cases[0]?.as_of
  const metrics = [
    { label: 'Open cases', value: cases.filter(c => c.status !== 'closed').length, tone: 'border-l-ink' },
    { label: 'Overdue', value: cases.filter(c => c.is_overdue).length, tone: 'border-l-alert' },
    { label: 'Waiting on someone else', value: cases.filter(c => c.status === 'waiting').length, tone: 'border-l-warn' },
  ]

  return <div className="mx-auto max-w-[1080px]">
    <div className="eyebrow">Arbio demo data{asOf && <> · as of {berlinTime(asOf, true)} (Berlin)</>}</div>
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="page-title">Cases</h1>
        <p className="mt-1 text-sm text-muted">Every guest problem is a case. A case closes only when the fix is confirmed and the guest has been told.</p>
      </div>
      <button className="primary-btn" onClick={onReplay}><Play size={15}/>Play the day</button>
    </div>

    {isPending && <div className="status-card mt-6">Loading cases…</div>}
    {isError && <div className="status-card mt-6 text-alert">{error instanceof Error ? error.message : 'Could not load cases'}</div>}
    {data && <>
      <div className="mt-6 grid gap-3 md:grid-cols-3">
        {metrics.map(m => <div key={m.label} className={`rounded-lg border border-l-4 border-border bg-white p-5 ${m.tone}`}>
          <div className="eyebrow">{m.label}</div><b className="mt-1 block font-display text-3xl">{m.value}</b>
        </div>)}
      </div>
      <div className="mt-6 space-y-4">{cases.map(item => <CaseCard key={item.id} item={item}/>)}</div>
    </>}
  </div>
}
