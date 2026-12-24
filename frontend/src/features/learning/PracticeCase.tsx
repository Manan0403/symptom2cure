import { Link, Navigate, useParams } from 'react-router-dom'
import { PRACTICE_CASES, REVIEW_LABEL, type LearningCase } from './cases'
import ChosenRubrics from './ChosenRubrics'
import { compareWithSample } from './feedback'
import FeedbackView from './FeedbackView'
import { CASE_START, useLearning } from './LearningContext'
import { addPick, removePick } from './picks'
import Ranking from './Ranking'
import RubricPicker from './RubricPicker'
import { primaryButton, textLink, useFocusOnChange } from './ui'

function CaseWork({ practice }: { practice: LearningCase }) {
  const { cases, updateCase } = useLearning()
  const { picks, ranked, showFeedback, attempts } = cases[practice.id] ?? CASE_START
  const mainHeading = useFocusOnChange(showFeedback)
  const rankingHeading = useFocusOnChange(ranked)
  const last = attempts.at(-1)

  // Changing the rubrics makes the ranking out of date, so it has to be asked for again.
  const remove = (id: number) => updateCase(practice.id, (current) => ({ picks: removePick(current.picks, id), ranked: false }))
  const submit = () => updateCase(practice.id, (current) => ({
    showFeedback: true,
    attempts: [...current.attempts, { submittedAt: new Date().toISOString(), picks: current.picks }],
  }))

  return (
    <>
      <p className="text-sm"><Link to="/learn" className={textLink}>Back to learning home</Link></p>
      <h1 className="mt-4 font-serif text-3xl font-bold tracking-tight">{practice.title}</h1>
      <p className="mt-1 text-sm text-ink-muted">{REVIEW_LABEL}</p>
      <div className="mt-5 max-w-2xl space-y-3 border-l-2 border-sage-border pl-4 text-base leading-7">
        {practice.story.map((text) => <p key={text}>{text}</p>)}
      </div>

      <section aria-labelledby="case-work" className="mt-8 border-t border-archival pt-6">
        <h2 id="case-work" ref={mainHeading} tabIndex={-1} className="mb-3 scroll-mt-32 font-serif text-2xl font-semibold focus:outline-none">{showFeedback ? 'Your feedback' : 'Choose the rubrics'}</h2>
        {showFeedback && last ? (
          <>
            <FeedbackView picks={last.picks} expected={practice.expected} />
            {attempts.length > 1 && (
              <section className="mt-7 max-w-3xl text-sm">
                <h3 className="font-serif text-xl font-semibold">Your attempts</h3>
                <ol className="mt-2 space-y-1">
                  {attempts.map((attempt, index) => (
                    <li key={index}>Attempt {index + 1}: found {compareWithSample(attempt.picks, practice.expected).found.length} of {practice.expected.length}</li>
                  ))}
                </ol>
              </section>
            )}
            <button type="button" onClick={() => updateCase(practice.id, () => ({ picks: [], ranked: false, showFeedback: false }))} className={`${primaryButton} mt-7`}>Try again</button>
          </>
        ) : (
          <>
            <p className="max-w-2xl text-sm leading-6 text-ink-muted">Pick one rubric for each symptom that stands out in the story. In Kent, “agg.” means made worse and “amel.” means made better.</p>
            <div className="mt-5 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
              <RubricPicker picks={picks} onRemove={remove}
                onAdd={(rubric) => updateCase(practice.id, (current) => current.showFeedback ? {} : { picks: addPick(current.picks, rubric), ranked: false })} />
              <div className="min-w-0">
                <h3 className="mb-2 font-serif text-xl font-semibold">Your rubrics</h3>
                <ChosenRubrics picks={picks} onRemove={remove} />
                {picks.length > 0 && !ranked && <button type="button" onClick={() => updateCase(practice.id, () => ({ ranked: true }))} className={`${primaryButton} mt-4`}>Rank remedies</button>}
              </div>
            </div>
            {ranked && (
              <section aria-labelledby="case-ranking" className="mt-8 border-t border-archival pt-6">
                <h2 id="case-ranking" ref={rankingHeading} tabIndex={-1} className="mb-3 scroll-mt-32 font-serif text-2xl font-semibold focus:outline-none">Ranking</h2>
                <Ranking picks={picks} />
                <p className="mt-6 text-sm text-ink-muted">You can still change your rubrics above and rank again. Submitting shows the sample answer.</p>
                <button type="button" onClick={submit} className={`${primaryButton} mt-3`}>Submit my rubrics</button>
              </section>
            )}
          </>
        )}
      </section>
    </>
  )
}

export default function PracticeCase() {
  const { caseId } = useParams()
  const practice = PRACTICE_CASES.find((row) => row.id === caseId)
  return practice ? <CaseWork key={practice.id} practice={practice} /> : <Navigate to="/learn" replace />
}
