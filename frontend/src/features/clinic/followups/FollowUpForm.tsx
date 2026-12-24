import { useRef, useState, type FormEvent } from 'react'
import type { CaseHistoryEntry } from '../../cases/CaseWorkspaceContext'
import { dayInIndia } from '../dates'
import { carriedForward, isDay } from './visits'

export interface FollowUpDraft {
  outcome: CaseHistoryEntry['followUpOutcome']
  note: string
  nextReviewDate: string
}

export const EMPTY_DRAFT: FollowUpDraft = { outcome: undefined, note: '', nextReviewDate: '' }

const OPTIONS = [['better', 'Better'], ['same', 'Same'], ['worse', 'Worse']] as const
const focusClass = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2'
const fieldClass = 'mt-1.5 w-full rounded-lg border border-archival bg-paper-50 px-3 py-2.5 text-sm text-ink focus:border-sage focus:outline-none focus-visible:ring-2 focus-visible:ring-sage'

interface Props {
  name: string
  visits: CaseHistoryEntry[]
  today: string
  draft: FollowUpDraft
  onChange: (draft: FollowUpDraft) => void
  onSave: () => void
  onCancel: () => void
}

export default function FollowUpForm({ name, visits, today, draft, onChange, onSave, onCancel }: Props) {
  const [error, setError] = useState('')
  const dateField = useRef<HTMLInputElement>(null)
  const carried = carriedForward(visits)

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!draft.outcome) return setError('Choose better, same or worse.')
    // A half-typed date reads as empty, so it would otherwise be dropped without a word.
    if (dateField.current?.validity.badInput) return setError('The next review date is not complete. Fill in the day, month and year, or clear it.')
    if (draft.nextReviewDate && !isDay(draft.nextReviewDate)) return setError('Check the next review date. The year needs four digits.')
    if (draft.nextReviewDate && draft.nextReviewDate < dayInIndia()) return setError('The next review date is in the past. Choose today or a later day, or clear it.')
    onSave()
  }

  return (
    <form onSubmit={submit} noValidate aria-label={`Follow-up for ${name}`} className="mt-4 max-w-2xl rounded-xl border border-archival bg-paper-100 p-4">
      <fieldset>
        <legend className="text-xs font-medium text-ink-muted">Since the last visit, the patient is</legend>
        <div className="mt-2 flex flex-wrap gap-x-6 gap-y-2">
          {OPTIONS.map(([value, label], index) => (
            <label key={value} className="flex items-center gap-2 py-1 text-sm">
              <input type="radio" name={`outcome-${name}`} autoFocus={index === 0} checked={draft.outcome === value} onChange={() => onChange({ ...draft, outcome: value })} className={`h-4 w-4 accent-sage ${focusClass}`} />{label}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_12rem]">
        <label className="min-w-0 text-xs font-medium text-ink-muted">Short note (optional)
          <input value={draft.note} onChange={(event) => onChange({ ...draft, note: event.target.value })} maxLength={300} className={fieldClass} />
        </label>
        <label className="min-w-0 text-xs font-medium text-ink-muted">Next review date (optional)
          <input ref={dateField} type="date" min={today} max="9999-12-31" value={draft.nextReviewDate} onChange={(event) => onChange({ ...draft, nextReviewDate: event.target.value })} className={fieldClass} />
        </label>
      </div>
      <dl className="mt-3 space-y-1 break-words text-xs leading-5 text-ink-muted">
        <div><dt className="inline font-semibold">Complaint: </dt><dd className="inline">{carried.chiefComplaint || 'Not recorded'}</dd></div>
        <div><dt className="inline font-semibold">Current medicines: </dt><dd className="inline">{carried.currentMedications || 'Not recorded'}</dd></div>
        <div><dt className="inline font-semibold">Allergies: </dt><dd className="inline">{carried.allergies || 'Not recorded'}</dd></div>
      </dl>
      <p className="mt-1 text-xs text-ink-muted">These are copied from earlier visits. To change them, add a visit in Case records instead.</p>
      {error && <p role="alert" className="mt-3 text-sm text-terracotta">{error}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        <button type="submit" className={`rounded-lg bg-sage px-3 py-2 text-xs font-semibold text-paper-50 hover:bg-sage-hover ${focusClass}`}>Save follow-up</button>
        <button type="button" onClick={onCancel} className={`rounded-lg border border-archival bg-paper-50 px-3 py-2 text-xs font-semibold text-ink hover:bg-paper-200 ${focusClass}`}>Cancel</button>
      </div>
    </form>
  )
}
