import type { AnalysisRubric } from '../../lib/api/client'
import { bookName } from './books'
import type { BookRubric, RubricSetting } from './combinedCase'

interface RubricEvidenceProps {
  rubric: BookRubric
  setting: RubricSetting
  /** This rubric in the latest ranking. Missing while it has not been checked. */
  checked?: AnalysisRubric
  failed: boolean
  onChange: (change: Partial<RubricSetting>) => void
}

/** Importance, must-have and the matching rubric in the other book, for one chosen rubric. */
export default function RubricEvidence({ rubric, setting, checked, failed, onChange }: RubricEvidenceProps) {
  const book = bookName(checked?.repertory ?? rubric.repertory_code)
  return (
    <div className="mt-2 space-y-2 font-sans text-xs text-ink-muted">
      {checked?.equivalents.length ? (
        <>
          <p>From {book}</p>
          {checked.equivalents.map((item) => <p key={item.rubric_id} className="break-words font-medium text-sage">+ {bookName(item.repertory)}: {item.path}</p>)}
        </>
      ) : (
        <p>{checked ? <span className="rounded border border-archival bg-paper-200 px-1.5 py-0.5 font-medium text-ink">{book} only</span>
          : `From ${book}. ${failed ? 'The other book was not checked.' : 'Checking the other book…'}`}</p>
      )}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <label className="flex items-center gap-1.5">
          Importance
          <select value={setting.importance} onChange={(event) => onChange({ importance: Number(event.target.value) })} aria-label={`Importance of ${rubric.path}`}
            className="rounded-md border border-archival bg-paper-50 px-2 py-1 text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-sage">
            {[1, 2, 3, 4].map((value) => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <label className="flex cursor-pointer items-center gap-1.5 py-1">
          <input type="checkbox" role="switch" checked={setting.mustHave} onChange={(event) => onChange({ mustHave: event.target.checked })} aria-label={`Must have ${rubric.path}`}
            className="h-4 w-4 accent-sage focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2" />
          Must have
        </label>
      </div>
    </div>
  )
}
