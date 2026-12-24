import type { SelectedRubric } from '../../lib/api/client'
import type { ExpectedRubric } from './cases'

export interface Feedback {
  found: ExpectedRubric[]
  /** Not found, but a broader or narrower rubric in the same branch was chosen. */
  close: { expected: ExpectedRubric; picks: SelectedRubric[] }[]
  missed: ExpectedRubric[]
  /** `near` is a sample rubric in the same branch, which the learner also chose. */
  extra: { pick: SelectedRubric; near?: ExpectedRubric }[]
}

const SEPARATOR = ' > '
const isInside = (path: string, branch: string) => path.startsWith(branch + SEPARATOR)
const isSameBranch = (a: string, b: string) => isInside(a, b) || isInside(b, a)

/** Compares by full path, because Kent has some paths twice and ids can change when the data is loaded again. */
export function compareWithSample(picks: SelectedRubric[], expected: ExpectedRubric[]): Feedback {
  const result: Feedback = { found: [], close: [], missed: [], extra: [] }
  for (const item of expected) {
    const near = picks.filter((pick) => isSameBranch(pick.path, item.path) && !expected.some((other) => other.path === pick.path))
    if (picks.some((pick) => pick.path === item.path)) result.found.push(item)
    else if (near.length) result.close.push({ expected: item, picks: near })
    else result.missed.push(item)
  }
  for (const pick of picks) {
    if (expected.some((item) => item.path === pick.path)) continue
    if (result.close.some((row) => row.picks.includes(pick))) continue
    result.extra.push({ pick, near: result.found.find((item) => isSameBranch(pick.path, item.path)) })
  }
  return result
}

/** Explains how a chosen rubric differs from a sample rubric in the same branch. */
export function explainDifference(pickPath: string, samplePath: string): string {
  const pickIsNarrower = isInside(pickPath, samplePath)
  const [broad, narrow] = pickIsNarrower ? [samplePath, pickPath] : [pickPath, samplePath]
  const added = narrow.slice(broad.length + SEPARATOR.length)
  if (!pickIsNarrower) return `Your rubric is broader. The sample rubric adds “${added}”, a detail from the story.`
  const reversal = /\bamel\b/.test(added) ? ' Here “amel.” means made better, so check it against the story.' : ' Use a narrower rubric when the story gives that detail.'
  return `Your rubric is narrower. It adds “${added}”, which the sample rubric leaves out.${reversal}`
}
