import { Fragment, useEffect, useRef, useState } from 'react'
import { api, type RemedyResult, type SelectedRubric } from '../../lib/api/client'
import { rubricLabel } from '../../lib/rubricPath'
import { DEFAULT_GRADE_WEIGHTS } from '../cases/CaseWorkspaceContext'
import { textLink } from './ui'

const SHOWN = 8

/** Leaves out a parent that several rubrics share, unless two of them would then read the same. */
function shortLabels(picks: SelectedRubric[]) {
  const labels = picks.map(rubricLabel)
  return labels.map(({ parent, leaf }) => {
    const shared = labels.filter((row) => row.parent === parent).length > 1
    const unique = labels.filter((row) => row.leaf === leaf).length === 1
    return !parent || (shared && unique) ? leaf : `${parent} › ${leaf}`
  })
}

function ScoreSum({ remedy, picks }: { remedy: RemedyResult; picks: SelectedRubric[] }) {
  const labels = shortLabels(picks)
  return (
    <p className="mt-1 text-sm leading-6 text-ink-muted">
      {picks.map((rubric, index) => {
        const grade = remedy.grid_vals[rubric.rubric_id]
        return (
          <Fragment key={rubric.rubric_id}>
            {index > 0 && ' + '}
            {labels[index]} <strong className="font-semibold tabular-nums text-ink">{grade ?? 0}</strong>{grade === undefined && ' (not listed)'}
          </Fragment>
        )
      })}
      {' = '}<strong className="font-semibold tabular-nums text-ink">{remedy.total_score}</strong>
    </p>
  )
}

/** Ranks the chosen rubrics and shows the grades behind each score. */
export default function Ranking({ picks, onRanked }: { picks: SelectedRubric[]; onRanked?: () => void }) {
  const [remedies, setRemedies] = useState<RemedyResult[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [retry, setRetry] = useState(0)
  const announce = useRef(onRanked)
  announce.current = onRanked
  const ids = picks.map((row) => row.rubric_id).join(',')

  useEffect(() => {
    let current = true
    setRemedies(null)
    setFailed(false)
    api.repertorize(ids.split(',').map(Number), DEFAULT_GRADE_WEIGHTS, 'KENT')
      .then((result) => {
        if (!current) return
        setRemedies(result.remedies)
        announce.current?.()
      })
      .catch(() => { if (current) setFailed(true) })
    return () => { current = false }
  }, [ids, retry])

  if (failed) {
    return (
      <p role="alert" className="text-sm text-terracotta">
        The remedies could not be ranked. Your rubrics are still here. Check your connection. <button type="button" onClick={() => setRetry((count) => count + 1)} className={textLink}>Rank again</button>
      </p>
    )
  }
  if (!remedies) return <p role="status" className="text-sm text-ink-muted">Ranking remedies…</p>
  if (!remedies.length) return <p className="text-sm text-ink-muted">Kent lists no remedy under the rubrics you chose. Some headings only group the rubrics below them.</p>
  return (
    <div>
      <p className="max-w-2xl text-sm leading-6 text-ink-muted">
        Kent printed remedies in three type styles. Plain type counts as grade 1, italic as 2 and bold as 3. The score is these grades added together. Remedies that cover more of your rubrics come first, then higher scores.
      </p>
      <ol className="mt-4 divide-y divide-ink-border border-y border-archival" aria-label="Ranked remedies">
        {remedies.slice(0, SHOWN).map((remedy) => (
          <li key={remedy.remedy_id} className="py-3">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <p className="font-serif text-lg font-semibold">{remedy.full_name}</p>
              <p className="text-sm tabular-nums">Score {remedy.total_score}, covers {remedy.coverage_count} of {picks.length}</p>
            </div>
            <ScoreSum remedy={remedy} picks={picks} />
          </li>
        ))}
      </ol>
      <p className="mt-3 max-w-2xl text-sm leading-6 text-ink-muted">
        {remedies.length > SHOWN && `Showing the first ${SHOWN} of ${remedies.length} remedies. `}This is arithmetic on the rubrics you chose. It does not say which remedy suits a patient.
      </p>
    </div>
  )
}
