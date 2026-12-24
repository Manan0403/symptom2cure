import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { SelectedRubric } from '../../lib/api/client'

const STORAGE_KEY = 'symptom2cure.learning.v1'

export interface GuidedProgress {
  step: number
  picks: SelectedRubric[]
  /** Stays true when the learner starts again. */
  finished: boolean
}

export interface CaseProgress {
  picks: SelectedRubric[]
  ranked: boolean
  showFeedback: boolean
  /** Oldest first. */
  attempts: { submittedAt: string; picks: SelectedRubric[] }[]
}

export interface LearningState {
  version: 1
  guided: GuidedProgress
  cases: Record<string, CaseProgress>
}

export const GUIDED_START: GuidedProgress = { step: 0, picks: [], finished: false }
export const CASE_START: CaseProgress = { picks: [], ranked: false, showFeedback: false, attempts: [] }
const EMPTY: LearningState = { version: 1, guided: GUIDED_START, cases: {} }

export type LearningProblem = 'unreadable' | 'not-saved' | null

interface LearningValue extends LearningState {
  problem: LearningProblem
  updateGuided: (updater: (current: GuidedProgress) => Partial<GuidedProgress>) => void
  updateCase: (caseId: string, updater: (current: CaseProgress) => Partial<CaseProgress>) => void
}

const LearningContext = createContext<LearningValue | null>(null)

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)

const isRubric = (value: unknown): value is SelectedRubric =>
  isRecord(value) && Number.isInteger(value.rubric_id) && typeof value.name === 'string' && typeof value.path === 'string'

const readPicks = (value: unknown): SelectedRubric[] => Array.isArray(value) ? value.filter(isRubric) : []

function readGuided(value: unknown): GuidedProgress {
  if (!isRecord(value)) return GUIDED_START
  const picks = readPicks(value.picks)
  const saved = typeof value.step === 'number' && Number.isInteger(value.step) ? Math.min(Math.max(value.step, 0), 4) : 0
  // The ranking steps need both rubrics.
  return { step: saved > 2 && picks.length < 2 ? 1 : saved, picks, finished: value.finished === true }
}

function readCase(value: unknown): CaseProgress {
  if (!isRecord(value)) return CASE_START
  const picks = readPicks(value.picks)
  const attempts = (Array.isArray(value.attempts) ? value.attempts : [])
    .filter(isRecord)
    .map((row) => ({ submittedAt: typeof row.submittedAt === 'string' ? row.submittedAt : '', picks: readPicks(row.picks) }))
  return { picks, attempts, ranked: value.ranked === true && picks.length > 0, showFeedback: value.showFeedback === true && attempts.length > 0 }
}

function readLearning(): { state: LearningState; problem: LearningProblem } {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (!saved) return { state: EMPTY, problem: null }
    const parsed: unknown = JSON.parse(saved)
    if (!isRecord(parsed) || parsed.version !== 1) return { state: EMPTY, problem: 'unreadable' }
    const cases = Object.fromEntries(Object.entries(isRecord(parsed.cases) ? parsed.cases : {}).map(([id, row]) => [id, readCase(row)]))
    return { state: { version: 1, guided: readGuided(parsed.guided), cases }, problem: null }
  } catch {
    return { state: EMPTY, problem: 'unreadable' }
  }
}

/** Practice progress. It has its own storage name, so it never mixes with free-study or clinic cases. */
export function LearningProvider({ children }: { children: ReactNode }) {
  const [initial] = useState(readLearning)
  const [state, setState] = useState(initial.state)
  const [problem, setProblem] = useState(initial.problem)
  const latest = useRef(initial.state)

  // Another tab saved practice. Take it over, so the next change here does not erase it.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key !== STORAGE_KEY) return
      const next = readLearning()
      if (next.problem) return
      latest.current = next.state
      setState(next.state)
      setProblem(null)
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const value = useMemo(() => {
    // Saved only when something changes, so unreadable saved data is not overwritten just by opening the page.
    const update = (updater: (current: LearningState) => LearningState) => {
      latest.current = updater(latest.current)
      setState(latest.current)
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(latest.current))
        setProblem(null)
      } catch {
        setProblem('not-saved')
      }
    }
    const updateGuided: LearningValue['updateGuided'] = (updater) =>
      update((current) => ({ ...current, guided: { ...current.guided, ...updater(current.guided) } }))
    const updateCase: LearningValue['updateCase'] = (caseId, updater) =>
      update((current) => {
        const row = current.cases[caseId] ?? CASE_START
        return { ...current, cases: { ...current.cases, [caseId]: { ...row, ...updater(row) } } }
      })
    return { ...state, problem, updateGuided, updateCase }
  }, [state, problem])

  return <LearningContext.Provider value={value}>{children}</LearningContext.Provider>
}

export function useLearning() {
  const value = useContext(LearningContext)
  if (!value) throw new Error('useLearning must be used inside LearningProvider')
  return value
}
