import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Check, ShieldAlert, Sparkles, UserCheck } from 'lucide-react'
import { IS_STATIC } from '../lib/api'
import { berlinTime } from '../lib/cases'
import { approveReply, fetchDraft, fetchInbox, type Approval, type InboxMessage } from '../lib/inbox'
import CaseCard from './CaseCard'

const SENDER_STYLE: Record<InboxMessage['sender'], string> = {
  guest: 'mr-auto',
  auto: 'ml-auto bg-base',
  team: 'ml-auto',
}

export default function InboxView({ initialMoment = null }: { initialMoment?: number | null }) {
  const inboxQuery = useQuery({ queryKey: ['inbox-s01'], queryFn: fetchInbox, retry: false })
  const inbox = inboxQuery.data
  const [index, setIndex] = useState(initialMoment ?? 0)
  const [reply, setReply] = useState('')
  const [sent, setSent] = useState<Record<string, { text: string; approval: Approval }>>({})

  const threadRef = useRef<HTMLDivElement | null>(null)
  const moment = inbox?.moments[Math.min(index, (inbox?.moments.length ?? 1) - 1)]
  const at = moment?.at
  const done = at ? sent[at] : undefined

  const draftQuery = useQuery({
    queryKey: ['inbox-draft', at],
    queryFn: () => fetchDraft(at!),
    enabled: Boolean(at) && !done,
    staleTime: Infinity,
    retry: false,
    refetchOnWindowFocus: false,
  })
  useEffect(() => {
    setReply(draftQuery.data?.draft_reply ?? '')
  }, [draftQuery.data, at])

  // Show the newest message (the one being answered), not the top of the thread.
  useEffect(() => {
    const box = threadRef.current
    if (box) box.scrollTop = box.scrollHeight
  }, [at, done, inbox])

  const approve = useMutation({
    mutationFn: (text: string) => approveReply(at!, text),
    onSuccess: (approval, text) => setSent(previous => ({ ...previous, [at!]: { text, approval } })),
  })

  if (inboxQuery.isPending) return <div className="status-card">Loading the inbox…</div>
  if (inboxQuery.isError) return <div className="status-card text-alert">{inboxQuery.error.message}</div>
  if (!inbox || !moment) return <div className="status-card">No messages.</div>

  const messages = inbox.messages.filter(message => message.at <= moment.at)
  const draft = draftQuery.data
  const needsHuman = draft?.confidence === 'needs_human'
  const caseNow = done ? done.approval.case : moment.case

  return <div className="mx-auto max-w-[1400px]">
    <div className="eyebrow">Guest Communication · {inbox.channel} · Situation S01</div>
    <h1 className="page-title">Inbox · {inbox.guest_name}</h1>
    <p className="mt-1 text-sm text-muted">{inbox.unit_name}. Claude drafts a reply; risky messages go straight to a person; nothing is sent until someone approves it.</p>

    <div className="mt-5 flex flex-wrap items-center gap-2">
      <span className="eyebrow">Guest message at</span>
      {inbox.moments.map((m, i) => <button key={m.at} onClick={() => setIndex(i)}
        className={`rounded-full px-3 py-1.5 text-xs font-semibold ${i === index ? 'bg-ink text-white' : 'bg-white ring-1 ring-border hover:ring-ink'}`}>
        {berlinTime(m.at)}{sent[m.at] && <Check size={12} className="ml-1 inline"/>}
      </button>)}
    </div>

    <div className="mt-4 grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <section className="flex min-w-0 flex-col overflow-hidden rounded-lg border border-border bg-white">
        <div ref={threadRef} className="max-h-[420px] space-y-3 overflow-auto bg-base/60 px-5 py-5">
          {messages.map((message, i) => <article key={i} className={`max-w-[88%] rounded-lg border border-border/60 bg-white p-4 ${SENDER_STYLE[message.sender]} ${message.at === moment.at ? 'ring-2 ring-ink' : ''}`}>
            <div className="flex justify-between gap-4 text-xs"><b>{message.name}</b><span className="shrink-0 text-muted">{berlinTime(message.at, true)}</span></div>
            <p className="mt-1.5 text-sm leading-6">{message.text}</p>
            {message.sender !== 'guest' && <div className="mt-2 text-[10px] font-semibold uppercase tracking-wide text-muted">{message.sender === 'auto' ? 'Automatic reply' : 'Scripted team reply in the replay'}</div>}
          </article>)}
          {done && <article className="ml-auto max-w-[88%] rounded-lg border border-success bg-success/5 p-4">
            <div className="flex justify-between gap-4 text-xs"><b>Guest Communication</b><span className="shrink-0 text-muted">{berlinTime(done.approval.sent_at, true)}</span></div>
            <p className="mt-1.5 text-sm leading-6">{done.text}</p>
            <div className="mt-2 text-[10px] font-semibold uppercase tracking-wide text-success">Approved by a person · demo, nothing was sent</div>
          </article>}
        </div>

        <div className="border-t border-border p-5">
          {done && <div className="rounded-lg bg-success/10 p-4 text-sm text-success">
            <div className="flex items-center gap-2 font-semibold"><Check size={16}/>Approved. The case reacted:</div>
            <ul className="mt-2 space-y-1 text-ink/80">{done.approval.effects.map(effect => <li key={effect}>→ {effect}</li>)}
              {done.approval.case.close_blockers.length > 0 && <li>→ Still cannot close: {done.approval.case.close_blockers.join('; ').toLowerCase()}</li>}</ul>
          </div>}

          {!done && draftQuery.isPending && <div className="animate-pulse space-y-3" aria-label="Loading reply draft"><div className="h-4 w-1/3 rounded bg-base"/><div className="h-24 rounded bg-base"/></div>}
          {!done && draftQuery.isError && <div className="rounded border border-alert/30 bg-alert/5 p-4 text-sm text-alert">{draftQuery.error.message}<button onClick={() => void draftQuery.refetch()} className="ml-3 underline">Try again</button></div>}

          {!done && draft && <>
            {needsHuman
              ? <div className="mb-3 rounded border border-warn/30 bg-warn/15 p-4"><div className="flex items-start gap-3"><ShieldAlert size={20} className="mt-0.5 shrink-0 text-warn"/><div><div className="font-semibold">A person must write this reply</div><p className="mt-1 text-sm text-muted">{draft.reason_if_needs_human} No model was called for this message.</p></div></div>
                  <div className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Facts you can use</div>
                  <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-ink/80">{draft.facts.map(fact => <li key={fact}>{fact}</li>)}</ul></div>
              : <div className="mb-3 flex flex-wrap items-center gap-3 text-[11px]"><span className="rounded bg-accent px-3 py-1.5 font-semibold"><Sparkles size={13} className="mr-1 inline"/>AI DRAFT · review before approving</span><span className="text-muted">Based on the facts and the case state; language: {draft.detected_language.toUpperCase()}</span></div>}
            <textarea value={reply} onChange={event => setReply(event.target.value)} aria-label="Reply"
              placeholder={needsHuman ? 'Write the reply yourself…' : ''}
              className="min-h-28 w-full resize-y rounded border border-border p-3 text-sm leading-6 outline-none focus:border-ink"/>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button className="primary-btn" disabled={approve.isPending || !reply.trim()} onClick={() => approve.mutate(reply.trim())}><UserCheck size={15}/>{approve.isPending ? 'Approving…' : needsHuman ? 'Approve and send as a person' : 'Approve and send'}</button>
              {!needsHuman && !IS_STATIC && <button className="secondary-btn" disabled={draftQuery.isFetching} onClick={() => void draftQuery.refetch()}>{draftQuery.isFetching ? 'Regenerating…' : 'Regenerate'}</button>}
              <button className="ghost-btn" onClick={() => setReply('')}>Clear</button>
            </div>
            {approve.isError && <p className="mt-2 text-xs text-alert">{approve.error.message}</p>}
          </>}
        </div>
      </section>

      <div>
        <div className="eyebrow mb-2">{done ? 'The case after your approval' : 'The case at this moment'} · {berlinTime(done ? done.approval.sent_at : moment.at, true)}</div>
        <CaseCard item={caseNow}/>
      </div>
    </div>
  </div>
}
