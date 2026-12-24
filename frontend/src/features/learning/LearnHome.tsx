import { Link } from 'react-router-dom'
import { GUIDED_CASE, REVIEW_LABEL } from './cases'
import { useLearning, type GuidedProgress } from './LearningContext'
import { primaryButton, textLink } from './ui'

function guidedStatus({ step, finished }: GuidedProgress) {
  if (step > 0 && step < 4) return `${finished ? 'Done once. Now on step' : 'On step'} ${step + 1} of 5`
  if (finished) return 'Done'
  return step === 4 ? 'On step 5 of 5' : 'Not started'
}

export default function LearnHome() {
  const { guided } = useLearning()
  return (
    <div className="max-w-3xl">
      <h1 className="font-serif text-3xl font-bold tracking-tight">Learn by working through a case</h1>
      <p className="mt-4 text-base leading-7 text-ink-muted">Read a made-up patient story, find the matching symptoms in Kent's repertory, and see how the remedies are ranked. No earlier knowledge is needed for the guided case.</p>

      <section aria-labelledby="guided-heading" className="mt-8 rounded-xl border border-sage-border bg-sage-light p-5">
        <h2 id="guided-heading" className="font-serif text-2xl font-semibold">Start here: {GUIDED_CASE.title.toLowerCase()}</h2>
        <p className="mt-2 text-sm leading-6">A guided first case in five short steps. Each term is explained as you meet it.</p>
        <p className="mt-1 text-sm text-ink-muted">{guidedStatus(guided)}. {REVIEW_LABEL}.</p>
        <Link to="/learn/guided" className={`${primaryButton} mt-4 inline-block`}>{guided.step === 0 ? 'Start the guided case' : guided.finished && guided.step === 4 ? 'Open the guided case' : 'Continue the guided case'}</Link>
      </section>

      <p className="mt-10 border-t border-archival pt-4 text-sm leading-6 text-ink-muted">
        Practice is saved in this browser only, apart from your own cases. To study freely, <Link to="/repertory" className={textLink}>open the repertory</Link>.
      </p>
    </div>
  )
}
