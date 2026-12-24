import { useRef, useState } from 'react'
import { Check, Minus } from 'lucide-react'
import type { AnalysisRemedy, AnalysisResult } from '../../lib/api/client'
import { rubricLabel } from '../../lib/rubricPath'
import { bookName } from './books'
import type { BookRubric } from './combinedCase'
import EvidenceCell, { points } from './EvidenceCell'
import type { CombinedAnalysis } from './useCombinedAnalysis'

const PAGE = 25
const focusRing = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-sage'
const quietButton = `rounded-lg border border-archival bg-paper-50 px-3 py-2 text-sm font-semibold text-ink hover:bg-paper-200 ${focusRing} focus-visible:ring-offset-2`

const labelOf = (path: string) => rubricLabel({ name: path.split(' > ').pop() ?? path, path })

function Method({ bonus }: { bonus: number }) {
  return (
    <details className="mt-3 text-sm leading-6 text-ink-muted">
      <summary className={`w-fit cursor-pointer rounded font-semibold text-ink ${focusRing}`}>How this ranking works</summary>
      <ul className="mt-2 max-w-3xl list-disc space-y-1 pl-5">
        <li>Kent prints three grades and Boericke two. Each grade is divided by its book's highest grade, so 1.00 is the strongest entry in either book.</li>
        <li>For each rubric, the book with the stronger entry gives the base points. A remedy loses nothing when the shorter book leaves it out.</li>
        <li>When both books list the remedy for the same symptom, {points(bonus)} is added. This needs a rubric match that a person has verified.</li>
        <li>The result is multiplied by the importance you set, and the rubrics are added up.</li>
        <li>Remedies that cover more rubrics come first, then higher scores. Equal remedies are in alphabetical order.</li>
        <li>A remedy that misses a must-have rubric is left out.</li>
      </ul>
    </details>
  )
}

function Support({ remedy, books }: { remedy: AnalysisRemedy; books: string[] }) {
  const both = remedy.per_rubric.filter((cell) => cell.agree > 1).length
  return (
    <>
      {books.map((code) => {
        const listed = remedy.per_rubric.some((cell) => cell.evidence[code])
        const Icon = listed ? Check : Minus
        return (
          <span key={code} className={`flex items-center gap-1 ${listed ? 'font-semibold text-sage' : 'text-ink-subtle'}`}>
            <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />{bookName(code)}{!listed && <span className="sr-only"> does not list it</span>}
          </span>
        )
      })}
      {both > 0 && <span className="block text-ink-muted">Agree on {both} of {remedy.coverage_total}</span>}
    </>
  )
}

function ResultsTable({ result, onSelectRemedy }: { result: AnalysisResult; onSelectRemedy: (remedyId: number, code: string) => void }) {
  const [shown, setShown] = useState(PAGE)
  const [openCell, setOpenCell] = useState('')
  const { remedies, rubrics, repertories } = result
  return (
    <>
      <p className="mt-4 text-xs leading-5 text-ink-muted">K is Kent, grades 1 to 3. B is Boericke, grades 1 to 2. Point at, tab to or tap a grade to see how its points are worked out. On a small screen, scroll the table sideways to see every rubric.</p>
      <div role="region" aria-label="Combined ranking table" tabIndex={0} className={`relative mt-3 overflow-x-auto rounded-xl border border-archival ${focusRing}`}>
        <table className="w-full border-collapse text-left text-xs">
          <caption className="sr-only">Remedies ranked on Kent and Boericke together, with the grades for each rubric</caption>
          <thead>
            <tr className="border-b border-archival bg-paper-200 align-bottom text-ink">
              <th scope="col" className="sticky left-0 z-20 min-w-[7.5rem] border-r border-archival bg-paper-200 p-2.5 font-serif sm:min-w-[11rem]">Rank and remedy</th>
              <th scope="col" className="p-2.5 font-serif">Covers</th>
              <th scope="col" className="p-2.5 font-serif">Score</th>
              <th scope="col" className="border-r border-archival p-2.5 font-serif">Listed in</th>
              {rubrics.map((rubric) => {
                const label = labelOf(rubric.path)
                return (
                  <th key={rubric.rubric_id} scope="col" className="min-w-[8rem] max-w-[12rem] p-2.5 font-serif" title={rubric.path}>
                    <span className="block break-words">{label.parent && <span className="font-normal text-ink-muted">{label.parent} › </span>}{label.leaf}</span>
                    <span className="mt-0.5 block font-sans font-normal text-ink-muted">{bookName(rubric.repertory)}, {rubric.path.split(' > ')[0]}</span>
                    <span className="block font-sans font-normal text-ink-muted">Importance {rubric.importance}{rubric.eliminative && ', must have'}</span>
                  </th>
                )
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-border">
            {remedies.slice(0, shown).map((row, index) => {
              const { remedy_id: remedyId, abbrev, full_name: fullName } = row.remedy
              const firstBook = repertories.find((code) => row.per_rubric.some((cell) => cell.evidence[code])) ?? repertories[0]
              return (
                <tr key={remedyId}>
                  <th scope="row" className="sticky left-0 z-10 border-r border-archival bg-paper-50 p-2.5 font-normal">
                    <span className="flex items-baseline gap-2">
                      <span className="tabular-nums text-ink-muted">{index + 1}</span>
                      <button type="button" onClick={() => onSelectRemedy(remedyId, firstBook)} aria-label={`${abbrev} ${fullName}, open remedy reference`} className={`min-w-0 rounded text-left hover:text-sage ${focusRing}`}>
                        <span className="block font-serif text-sm font-bold text-ink underline decoration-ink-faint underline-offset-2">{abbrev}</span>
                        <span className="block break-words text-ink-muted">{fullName}</span>
                      </button>
                    </span>
                  </th>
                  <td className="p-2.5 font-semibold tabular-nums">{row.coverage}/{row.coverage_total}</td>
                  <td className="p-2.5 font-bold tabular-nums text-terracotta">{points(row.score)}</td>
                  <td className="whitespace-nowrap border-r border-archival p-2.5"><Support remedy={row} books={repertories} /></td>
                  {rubrics.map((rubric) => {
                    const cell = row.per_rubric.find((item) => item.rubric_id === rubric.rubric_id)
                    const cellKey = `${remedyId}-${rubric.rubric_id}`
                    return (
                      <td key={rubric.rubric_id} className="p-1.5">
                        {cell ? <EvidenceCell cell={cell} rubric={rubric} remedyAbbrev={abbrev} result={result} open={openCell === cellKey}
                          onOpen={() => setOpenCell(cellKey)} onClose={() => setOpenCell((current) => current === cellKey ? '' : current)} />
                          : <span className="px-2 text-ink-subtle"><span aria-hidden="true">–</span><span className="sr-only">Not listed</span></span>}
                      </td>
                    )
                  })}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-ink-muted">
        <span>Showing {Math.min(shown, remedies.length)} of {remedies.length} remedies.</span>
        {remedies.length > shown && <button type="button" onClick={() => setShown((count) => count + PAGE)} className={quietButton}>Show {Math.min(PAGE, remedies.length - shown)} more</button>}
      </div>
    </>
  )
}

interface CombinedResultsProps {
  rubrics: BookRubric[]
  analysis: CombinedAnalysis
  onMergeOverlap: (removeId: number, keepId: number) => void
  onSelectRemedy: (remedyId: number, code: string) => void
}

export default function CombinedResults({ rubrics, analysis, onMergeOverlap, onSelectRemedy }: CombinedResultsProps) {
  const heading = useRef<HTMLHeadingElement>(null)
  const { result, loading, error, retry } = analysis
  const chosen = new Set(rubrics.map((rubric) => rubric.rubric_id))
  const overlaps = result?.overlaps.filter((pair) => pair.every((id) => chosen.has(id))) ?? []
  const noMatches = !loading && result?.rubrics.every((rubric) => !rubric.equivalents.length)
  const mustHaves = result?.rubrics.filter((rubric) => rubric.eliminative).length ?? 0

  const removeOverlap = (removeId: number, keepId: number) => {
    onMergeOverlap(removeId, keepId)
    // The pressed button goes away, so keyboard focus needs somewhere to go.
    heading.current?.focus()
  }

  return (
    <section aria-labelledby="combined-heading" aria-busy={loading} className="mt-8 rounded-2xl border border-archival bg-paper-50 p-4 shadow-paper sm:p-6">
      <h3 id="combined-heading" ref={heading} tabIndex={-1} className={`scroll-mt-32 rounded font-serif text-xl font-bold text-ink ${focusRing}`}>Kent and Boericke combined ranking</h3>
      <p className="mt-1 max-w-3xl text-sm leading-6 text-ink-muted">This is arithmetic on the rubrics you chose, for study only. It does not say which remedy suits a patient.</p>
      <Method bonus={result?.agreement_bonus ?? 0.25} />

      <p role="status" className="mt-3 text-sm text-ink-muted">
        {!rubrics.length ? 'No rubrics chosen yet. Add rubrics from Kent, Boericke or both, and the ranking appears here.'
          : loading ? (result ? 'Updating the ranking…' : 'Ranking remedies…') : ''}
      </p>

      {error && (
        <div role="alert" className="mt-3 text-sm text-terracotta">
          <p>{error}</p>
          <button type="button" onClick={retry} className={`mt-3 ${quietButton}`}>Try again</button>
        </div>
      )}

      {rubrics.length > 0 && result && (
        <div className={loading ? 'opacity-60' : ''}>
          {overlaps.map((pair) => {
            const rows = pair.flatMap((id) => result.rubrics.filter((rubric) => rubric.rubric_id === id))
            return (
              <div key={pair.join('-')} role="group" aria-label="Symptom counted twice" className="mt-3 rounded-xl border border-terracotta-border bg-terracotta-light p-3 text-sm leading-6 text-ink">
                <p><strong>This symptom counts twice.</strong> {rows.map((row) => `${row.path} (${bookName(row.repertory)})`).join(' and ')} are the same symptom in two books. Remove one: its match in the other book still counts.</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {rows.map((row, index) => <button key={row.rubric_id} type="button" onClick={() => removeOverlap(row.rubric_id, rows[1 - index].rubric_id)} className={quietButton}>Remove the {bookName(row.repertory)} rubric</button>)}
                </div>
              </div>
            )
          })}
          {noMatches && <p className="mt-3 max-w-3xl text-sm leading-6 text-ink">None of your rubrics has a verified match in the other book yet, so each one is scored from its own book only; this does not mean that the books disagree.</p>}
          {result.remedies.length ? <ResultsTable result={result} onSelectRemedy={onSelectRemedy} />
            : <p className="mt-3 max-w-3xl text-sm leading-6 text-ink">
              {mustHaves ? `No remedy covers ${mustHaves === 1 ? 'your must-have rubric' : `all ${mustHaves} must-have rubrics`}. Turn off Must have on a rubric to see more remedies.`
                : 'The books list no remedy under the rubrics you chose. Some headings only group the rubrics below them.'}
            </p>}
        </div>
      )}
    </section>
  )
}
