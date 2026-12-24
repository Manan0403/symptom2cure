import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { GUIDED_CASE, REVIEW_LABEL } from './cases'
import ChosenRubrics from './ChosenRubrics'
import { useLearning } from './LearningContext'
import { addPick, removePick } from './picks'
import Ranking from './Ranking'
import RubricPicker from './RubricPicker'
import { primaryButton, quietButton, textLink, useFocusOnChange } from './ui'

const STEPS = ['Read the story', 'Find the first rubric', 'Find the second rubric', 'Rank the remedies', 'Read the scores']

export default function GuidedCase() {
  const { guided: { step, picks }, updateGuided } = useLearning()
  const [scoresShown, setScoresShown] = useState(false)
  const heading = useFocusOnChange(step)
  const has = (index: number) => picks.some((row) => row.path === GUIDED_CASE.expected[index].path)
  const others = picks.filter((row) => !GUIDED_CASE.expected.some((item) => item.path === row.path))
  const goTo = (next: number) => {
    setScoresShown(false)
    updateGuided(() => ({ step: next }))
  }

  const picker = (
    <RubricPicker picks={picks}
      onAdd={(rubric) => updateGuided((current) => ({ picks: addPick(current.picks, rubric) }))}
      onRemove={(id) => updateGuided((current) => ({ picks: removePick(current.picks, id) }))} />
  )
  const chosen = <ChosenRubrics picks={picks} onRemove={(id) => updateGuided((current) => ({ picks: removePick(current.picks, id) }))} />
  const otherNote = others.length > 0 && (
    <p className="mt-3 text-sm leading-6 text-ink-muted">This walkthrough does not use {others.map((row) => row.path).join('; ')}. Remove it to go on, so that the sums stay short.</p>
  )

  let body: ReactNode
  if (step === 0) {
    body = (
      <>
        <p className="max-w-2xl">Look for what is wrong, when it happens, and what makes it better or worse. Here the skin itches. It is worst at night, and warmth starts it.</p>
        <button type="button" onClick={() => goTo(1)} className={`${primaryButton} mt-5`}>I have read the story</button>
      </>
    )
  } else if (step === 1 || step === 2) {
    const target = step - 1
    const found = has(target)
    const ready = found && others.length === 0 && (step === 1 || has(0))
    body = (
      <>
        {step === 1 ? (
          <>
            <p className="max-w-2xl">A <strong>repertory</strong> is a book of symptoms that lists remedies under each one. This one is by James Tyler Kent. It is split into <strong>chapters</strong>, mostly parts of the body. Each symptom entry is called a <strong>rubric</strong>.</p>
            <p className="mt-3 max-w-2xl">Start with “worst at night”. Choose the chapter SKIN, open ITCHING, then press the plus button beside night. You can also search for “itching night” and add SKIN &gt; ITCHING &gt; night.</p>
          </>
        ) : (
          <>
            <p className="max-w-2xl">Now find the second symptom yourself: the itching starts whenever Ravi gets warm. A smaller entry inside a rubric is a <strong>sub-rubric</strong>. The one you need is close to the first.</p>
            <details className="mt-3"><summary className="cursor-pointer text-sm font-semibold text-sage">Show a hint</summary><p className="mt-1 text-sm">Open SKIN, then ITCHING, and look for “warm, on becoming”.</p></details>
          </>
        )}
        <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
          {picker}
          <div className="min-w-0">
            <h2 className="mb-2 font-serif text-xl font-semibold">Your rubrics</h2>
            {chosen}
            <div aria-live="polite">
              {found && <p className="mt-4 rounded-lg border border-sage-border bg-sage-light p-3 text-sm leading-6">You found it. {GUIDED_CASE.expected[target].reason}</p>}
              {step === 2 && !has(0) && <p className="mt-3 text-sm leading-6 text-ink-muted">You also need the first rubric again: {GUIDED_CASE.expected[0].path}.</p>}
              {otherNote}
            </div>
            {ready && <button type="button" onClick={() => goTo(step + 1)} className={`${primaryButton} mt-4`}>{step === 1 ? 'Find the second rubric' : 'Go to ranking'}</button>}
          </div>
        </div>
      </>
    )
  } else if (step === 3) {
    body = (
      <>
        <p className="max-w-2xl">You have turned the story into two rubrics. Ranking looks up every remedy that Kent lists under them and puts those covering more rubrics first. This is called <strong>repertorization</strong>.</p>
        <div className="mt-5 max-w-2xl"><ChosenRubrics picks={picks} /></div>
        <button type="button" onClick={() => goTo(4)} className={`${primaryButton} mt-5`}>Rank remedies</button>
      </>
    )
  } else {
    body = (
      <>
        <p className="max-w-2xl">Each remedy has a <strong>grade</strong> under each rubric: how strongly Kent marked it there. Follow one line below from left to right to see its grades add up to its score.</p>
        <div className="mt-5"><Ranking picks={picks} onRanked={() => setScoresShown(true)} /></div>
        <p className="mt-5 max-w-2xl">Next, a doctor would compare the remedies in a <strong>materia medica</strong>, a book that describes each remedy, before choosing one. The ranking does not choose for you.</p>
        {scoresShown && <Link to="/learn" onClick={() => updateGuided(() => ({ finished: true }))} className={`${primaryButton} mt-5 inline-block`}>Finish the guided case</Link>}
      </>
    )
  }

  return (
    <>
      <p className="text-sm"><Link to="/learn" className={textLink}>Back to learning home</Link></p>
      <div className="mt-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-serif text-3xl font-bold tracking-tight">{GUIDED_CASE.title}</h1>
          <p className="mt-1 text-sm text-ink-muted">{REVIEW_LABEL}</p>
        </div>
        {(step > 0 || picks.length > 0) && <button type="button" onClick={() => updateGuided(() => ({ step: 0, picks: [] }))} className={quietButton}>Start again</button>}
      </div>
      <div className="mt-5 max-w-2xl space-y-3 border-l-2 border-sage-border pl-4 text-base leading-7">
        {GUIDED_CASE.story.map((text) => <p key={text}>{text}</p>)}
      </div>
      <section aria-labelledby="guided-step" className="mt-8 border-t border-archival pt-6 text-base leading-7">
        <h2 id="guided-step" ref={heading} tabIndex={-1} className="mb-3 scroll-mt-32 font-serif text-2xl font-semibold focus:outline-none">{STEPS[step]} <span className="font-sans text-sm font-normal text-ink-muted">Step {step + 1} of {STEPS.length}</span></h2>
        {body}
      </section>
    </>
  )
}
