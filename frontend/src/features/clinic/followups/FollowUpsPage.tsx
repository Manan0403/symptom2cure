import { useRef, useState } from 'react'
import { useCaseWorkspace, type CaseHistoryEntry, type PatientCase } from '../../cases/CaseWorkspaceContext'
import { dayInIndia } from '../dates'
import { useToday } from '../queue/useToday'
import FollowUpForm, { EMPTY_DRAFT, type FollowUpDraft } from './FollowUpForm'
import OutcomeHistory from './OutcomeHistory'
import { carriedForward, daysBetween, formatDay, reviewDay, visitDay, visitsNewestFirst } from './visits'

const focusClass = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2'

interface PatientRow {
  patient: PatientCase
  visits: CaseHistoryEntry[]
  due: string | null
}

function dueText(due: string | null, today: string) {
  if (!due) return 'No review date'
  const days = daysBetween(today, due)
  if (days === 0) return 'Due today'
  const count = `${Math.abs(days)} ${Math.abs(days) === 1 ? 'day' : 'days'}`
  return days < 0 ? `${count} overdue, was due ${formatDay(due)}` : `Due in ${count}, on ${formatDay(due)}`
}

export default function FollowUpsPage() {
  const { activeCase, savedCases, storageFailed, updateCase } = useCaseWorkspace()
  const [drafts, setDrafts] = useState<Record<string, FollowUpDraft>>({})
  const [lastAdded, setLastAdded] = useState<{ caseId: string; visitId: string } | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const today = useToday()

  // The working case is the newest copy, and it may not be saved yet.
  const cases = [activeCase, ...savedCases.filter((row) => row.id !== activeCase.id)]
  const rows: PatientRow[] = cases
    .map((patient) => {
      const visits = visitsNewestFirst(patient, today)
      return { patient, visits, due: reviewDay(visits) }
    })
    .filter((row) => row.visits.length > 0)
    .sort((a, b) => (a.due ?? '').localeCompare(b.due ?? '') || a.patient.caseLabel.localeCompare(b.patient.caseLabel))

  const groups = [
    { title: 'Overdue', empty: 'Nobody is overdue.', rows: rows.filter(({ due }) => due && due < today) },
    { title: 'Due today', empty: 'Nobody is due today.', rows: rows.filter(({ due }) => due === today) },
    { title: 'Coming up', empty: 'No later reviews are planned.', rows: rows.filter(({ due }) => due && due > today) },
    { title: 'No review date', empty: '', rows: rows.filter(({ due }) => !due) },
  ]

  const setDraft = (caseId: string, draft: FollowUpDraft | null) => setDrafts((current) => {
    const next = { ...current }
    if (draft) next[caseId] = draft
    else delete next[caseId]
    return next
  })

  const save = (caseId: string, draft: FollowUpDraft) => {
    const now = new Date()
    const visitDate = dayInIndia(now)
    const visitId = crypto.randomUUID?.() ?? `visit-${now.getTime()}`
    updateCase(caseId, (current) => ({
      history: [{
        id: visitId, createdAt: now.toISOString(), kind: 'visit', visitType: 'follow-up', visitDate,
        ...carriedForward(visitsNewestFirst(current, visitDate)),
        followUpOutcome: draft.outcome, followUpResponse: draft.note.trim(), nextReviewDate: draft.nextReviewDate,
      }, ...(current.history ?? [])],
    }))
    setDraft(caseId, null)
    setLastAdded({ caseId, visitId })
    // The row moves to another group, so focus goes to the top, next to the message.
    heading.current?.focus()
  }

  const cancel = (caseId: string) => {
    setDraft(caseId, null)
    document.getElementById(`follow-up-${caseId}`)?.focus()
  }

  // Looked up again each time, so the message goes away if the visit does (for example after a demo reset).
  const addedTo = rows.find(({ patient }) => patient.id === lastAdded?.caseId)
  const added = addedTo?.visits.find((visit) => visit.id === lastAdded?.visitId)

  return (
    <section aria-labelledby="follow-ups-heading">
      <h1 id="follow-ups-heading" ref={heading} tabIndex={-1} className={`scroll-mt-32 font-serif text-3xl font-bold tracking-tight ${focusClass}`}>Follow-ups</h1>
      <p role="status" className="mt-2 text-sm text-sage">
        {addedTo && added && !storageFailed && `Follow-up saved for ${addedTo.patient.caseLabel}. ${added.nextReviewDate ? `Next review ${formatDay(added.nextReviewDate)}.` : 'No next review date.'}`}
      </p>
      {rows.length ? groups.map((group) => (group.rows.length > 0 || group.empty) && (
        <section key={group.title} aria-label={group.title} className="mt-6">
          <h2 className="font-serif text-xl font-semibold">{group.title} <span className="font-sans text-sm font-normal text-ink-muted">({group.rows.length})</span></h2>
          {group.rows.length ? (
            <ul className="mt-3 divide-y divide-ink-border border-y border-archival">
              {group.rows.map(({ patient, visits, due }) => {
                const draft = drafts[patient.id]
                return (
                  <li key={patient.id} id={`follow-up-${patient.id}`} tabIndex={-1} className={`scroll-mt-32 py-4 ${focusClass}`}>
                    <div className="flex flex-wrap items-start gap-x-4 gap-y-3">
                      <div className="min-w-0 flex-1 basis-56 break-words">
                        <h3 className="font-serif text-lg font-semibold">{patient.caseLabel} <span className="font-sans text-xs font-normal text-ink-muted">{patient.patientCode}</span></h3>
                        <p className="text-sm text-ink-muted">{carriedForward(visits).chiefComplaint || 'Complaint not recorded'}</p>
                        <p className={`mt-1 text-xs ${due && due < today ? 'font-semibold text-terracotta' : 'text-ink-muted'}`}>{dueText(due, today)}</p>
                        {visits[0].followUpResponse && <p className="mt-1 text-xs text-ink-muted">Note from {formatDay(visitDay(visits[0]))}: {visits[0].followUpResponse}</p>}
                      </div>
                      {!draft && <button type="button" onClick={() => setDraft(patient.id, EMPTY_DRAFT)} className={`rounded-lg bg-sage px-3 py-2 text-xs font-semibold text-paper-50 hover:bg-sage-hover ${focusClass}`}>Record follow-up</button>}
                    </div>
                    <OutcomeHistory visits={visits} name={patient.caseLabel} />
                    {draft && <FollowUpForm name={patient.caseLabel} visits={visits} today={today} draft={draft}
                      onChange={(next) => setDraft(patient.id, next)} onSave={() => save(patient.id, draft)} onCancel={() => cancel(patient.id)} />}
                  </li>
                )
              })}
            </ul>
          ) : <p className="mt-2 text-sm text-ink-muted">{group.empty}</p>}
        </section>
      )) : (
        <p className="mt-5 rounded-xl border-2 border-dashed border-archival p-6 text-sm text-ink-muted">Nobody has a recorded visit yet. Choose Load demo patients, or add a visit in Case records.</p>
      )}
    </section>
  )
}
