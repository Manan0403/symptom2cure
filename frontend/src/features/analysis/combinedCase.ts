import type { SelectedRubric } from '../../lib/api/client'
import type { PatientCase } from '../cases/CaseWorkspaceContext'

export interface BookRubric extends SelectedRubric {
  repertory_code: string
}

export interface RubricSetting {
  importance: number
  mustHave: boolean
}

/**
 * The case's `basket` always belongs to its single book, so the single-book ranking never sees a
 * rubric from elsewhere. The combined ranking uses that basket plus `otherRubrics`.
 */
export interface CombinedSetup {
  enabled: boolean
  otherRubrics: BookRubric[]
  settings: Record<number, RubricSetting>
}

export const EMPTY_SETUP: CombinedSetup = { enabled: false, otherRubrics: [], settings: {} }
export const DEFAULT_SETTING: RubricSetting = { importance: 1, mustHave: false }

const setupOf = (row: PatientCase) => row.combined ?? EMPTY_SETUP

/** Every rubric that the combined ranking uses. */
export function combinedRubrics(row: PatientCase): BookRubric[] {
  const own = row.basket.filter((rubric, index) => row.basket.findIndex((item) => item.rubric_id === rubric.rubric_id) === index)
    .map((rubric) => ({ ...rubric, repertory_code: row.repertoryCode }))
  const ids = new Set(own.map((rubric) => rubric.rubric_id))
  return [...own, ...setupOf(row).otherRubrics.filter((rubric) => !ids.has(rubric.rubric_id))]
}

/** The rubrics that the screen shows in the case's present mode. */
export function currentRubrics(row: PatientCase): SelectedRubric[] {
  return row.combined?.enabled ? combinedRubrics(row) : row.basket
}

/** Adds to the single book's basket, unless the case has moved to another book since. */
export function addToBasket(row: PatientCase, rubric: SelectedRubric, code: string): Partial<PatientCase> {
  if (code !== row.repertoryCode || row.basket.some((item) => item.rubric_id === rubric.rubric_id)) return {}
  return { basket: [...row.basket, rubric] }
}

export function addRubric(row: PatientCase, rubric: SelectedRubric, code: string): Partial<PatientCase> {
  if (combinedRubrics(row).some((item) => item.rubric_id === rubric.rubric_id)) return {}
  if (code === row.repertoryCode) return { basket: [...row.basket, rubric] }
  const setup = setupOf(row)
  return { combined: { ...setup, otherRubrics: [...setup.otherRubrics, { ...rubric, repertory_code: code }] } }
}

export function removeRubric(row: PatientCase, rubricId: number): Partial<PatientCase> {
  const basket = row.basket.filter((item) => item.rubric_id !== rubricId)
  if (!row.combined) return { basket }
  const { [rubricId]: _removed, ...settings } = row.combined.settings
  return { basket, combined: { ...row.combined, settings, otherRubrics: row.combined.otherRubrics.filter((item) => item.rubric_id !== rubricId) } }
}

export function changeSetting(row: PatientCase, rubricId: number, change: Partial<RubricSetting>): Partial<PatientCase> {
  const setup = setupOf(row)
  const setting = { ...DEFAULT_SETTING, ...setup.settings[rubricId], ...change }
  return { combined: { ...setup, settings: { ...setup.settings, [rubricId]: setting } } }
}

/** Removes one of two matching rubrics. The other takes the higher importance, and Must have if either had it. */
export function mergeOverlap(row: PatientCase, removeId: number, keepId: number): Partial<PatientCase> {
  const settings = setupOf(row).settings
  const removed = settings[removeId] ?? DEFAULT_SETTING
  const kept = settings[keepId] ?? DEFAULT_SETTING
  const merged = changeSetting(row, keepId, { importance: Math.max(removed.importance, kept.importance), mustHave: removed.mustHave || kept.mustHave })
  return { ...merged, ...removeRubric({ ...row, ...merged }, removeId) }
}

/** Reads the saved setup. Damaged data gives a clean one instead of a broken page. */
export function readSetup(saved: unknown): CombinedSetup | undefined {
  if (!saved || typeof saved !== 'object') return undefined
  const { enabled, otherRubrics, settings } = saved as Partial<CombinedSetup>
  const rubrics = Array.isArray(otherRubrics) ? otherRubrics.filter((item) => item && Number.isInteger(item.rubric_id) && typeof item.path === 'string' && typeof item.repertory_code === 'string') : []
  const valid = Object.entries(settings && typeof settings === 'object' ? settings : {}).filter(([, item]) => item && [1, 2, 3, 4].includes(item.importance) && typeof item.mustHave === 'boolean')
  return { enabled: enabled === true, otherRubrics: rubrics, settings: Object.fromEntries(valid) }
}

/** Changing the single book empties the basket. The combined ranking keeps its rubrics. */
export function keepForCombined(row: PatientCase): Partial<PatientCase> {
  return row.combined ? { combined: { ...row.combined, otherRubrics: combinedRubrics(row) } } : {}
}
