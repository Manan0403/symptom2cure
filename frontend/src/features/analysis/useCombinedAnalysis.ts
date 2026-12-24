import { useEffect, useState } from 'react'
import { api, ApiError, type AnalysisResult, type AnalysisRubricInput } from '../../lib/api/client'
import { BOOK_CODES } from './books'

const TYPING_PAUSE_MS = 250
const MAX_RUBRICS = 100

interface Outcome {
  caseId: string
  key: string
  result?: AnalysisResult
  error?: string
}

export interface CombinedAnalysis {
  /** While a new ranking loads, this is still the previous one for the same case. */
  result?: AnalysisResult
  loading: boolean
  error?: string
  retry: () => void
}

function describeError(error: unknown) {
  if (error instanceof ApiError && error.status === 422) {
    return 'The server did not accept these rubrics. One of them may no longer be in the books. Remove rubrics from the list until the ranking works again.'
  }
  return 'The combined ranking could not be calculated. Your rubrics are still here. Check your connection, then try again.'
}

/** Ranks again whenever the rubrics or their settings change. */
export function useCombinedAnalysis(caseId: string, rubrics: AnalysisRubricInput[], enabled: boolean): CombinedAnalysis {
  const key = enabled && rubrics.length ? JSON.stringify(rubrics) : ''
  const [outcome, setOutcome] = useState<Outcome | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!key) { setOutcome(null); return }
    if (rubrics.length > MAX_RUBRICS) { setOutcome({ caseId, key, error: `The combined ranking takes up to ${MAX_RUBRICS} rubrics. Remove ${rubrics.length - MAX_RUBRICS} to continue.` }); return }
    let latest = true
    const finish = (value: Pick<Outcome, 'result' | 'error'>) => { if (latest) setOutcome({ caseId, key, ...value }) }
    const timer = setTimeout(() => {
      api.analyse(JSON.parse(key) as AnalysisRubricInput[], BOOK_CODES)
        .then((result) => finish({ result }))
        .catch((error: unknown) => finish({ error: describeError(error) }))
    }, TYPING_PAUSE_MS)
    // A slower reply for earlier rubrics must not replace a newer ranking.
    return () => { latest = false; clearTimeout(timer) }
  }, [caseId, key, attempt])

  const current = key && outcome?.caseId === caseId ? outcome : null
  return {
    result: current?.result,
    loading: Boolean(key) && current?.key !== key,
    error: current?.key === key ? current?.error : undefined,
    retry: () => { setOutcome(null); setAttempt((count) => count + 1) },
  }
}
