import { type ReactNode } from 'react'
import type { SelectedRubric } from '../../lib/api/client'
import type { ExpectedRubric } from './cases'
import { compareWithSample, explainDifference } from './feedback'

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-7">
      <h3 className="font-serif text-xl font-semibold">{title}</h3>
      <ul className="mt-2 divide-y divide-ink-border border-y border-archival">{children}</ul>
    </section>
  )
}

function Sample({ item }: { item: ExpectedRubric }) {
  return (
    <>
      <p className="break-words font-semibold">{item.path}</p>
      <p className="text-ink-muted">{item.reason}</p>
    </>
  )
}

const rowClass = 'py-3 text-sm leading-6'

export default function FeedbackView({ picks, expected }: { picks: SelectedRubric[]; expected: ExpectedRubric[] }) {
  const { found, close, missed, extra } = compareWithSample(picks, expected)
  return (
    <div className="max-w-3xl">
      <p className="text-base leading-7">
        You found {found.length} of the {expected.length} rubrics in the sample answer.{close.length > 0 && ` You came close on ${close.length} more.`}
      </p>
      {found.length > 0 && <Group title="Found">{found.map((item) => <li key={item.path} className={rowClass}><Sample item={item} /></li>)}</Group>}
      {close.length > 0 && (
        <Group title="Close">
          {close.map((row) => (
            <li key={row.expected.path} className={rowClass}>
              <Sample item={row.expected} />
              {row.picks.map((pick) => (
                <p key={pick.rubric_id} className="mt-2 break-words border-l-2 border-cobalt-border pl-3">You chose {pick.path}. {explainDifference(pick.path, row.expected.path)}</p>
              ))}
            </li>
          ))}
        </Group>
      )}
      {missed.length > 0 && <Group title="Missed">{missed.map((item) => <li key={item.path} className={rowClass}><Sample item={item} /></li>)}</Group>}
      {extra.length > 0 && (
        <Group title="Not in the sample answer">
          {extra.map(({ pick, near, opposite, covers }) => (
            <li key={pick.rubric_id} className={rowClass}>
              <p className="break-words font-semibold">{pick.path}</p>
              <p className="text-ink-muted">{opposite
                ? `This says the opposite of ${opposite.path}. In Kent, “amel.” means made better and “do not amel.” means not made better. Check it against the story.`
                : covers
                ? `This is a broad heading above ${covers} of the sample rubrics. The story gives enough detail to choose the more exact rubrics below it.`
                : near
                ? `This is close to ${near.path}, which you also chose. ${explainDifference(pick.path, near.path)}`
                : 'Being outside the sample answer does not make it wrong. Check which words in the story led you to it.'}</p>
            </li>
          ))}
        </Group>
      )}
      <p className="mt-5 text-sm leading-6 text-ink-muted">This feedback is about choosing rubrics only. It does not judge any remedy.</p>
    </div>
  )
}
