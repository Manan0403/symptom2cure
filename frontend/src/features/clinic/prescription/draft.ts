import type { Prescription } from '../types'
import { newId } from './clinicParts'

const KEY_PREFIX = 'symptom2cure.prescription-draft.v1.'

/** These limits keep a full prescription on one A4 page, even typed in capitals. */
export const LIMITS = { items: 6, potency: 20, dose: 80, duration: 40, advice: 300, adviceLines: 6 }

export interface DraftItem {
  key: string
  remedyId: number | null
  remedyName: string
  potency: string
  dose: string
  duration: string
}

export interface Draft {
  /** Becomes the prescription's id, so saving the same draft twice adds one record. */
  id: string
  /** The version being corrected, or null for a new prescription. */
  correctsId: string | null
  items: DraftItem[]
  advice: string
}

export const emptyItem = (): DraftItem => ({ key: newId(), remedyId: null, remedyName: '', potency: '', dose: '', duration: '' })
export const emptyDraft = (): Draft => ({ id: newId(), correctsId: null, items: [emptyItem()], advice: '' })

export function correctionOf(row: Prescription): Draft {
  return { id: newId(), correctsId: row.id, items: row.items.map((item) => ({ key: newId(), ...item })), advice: row.advice }
}

export function hasContent(draft: Draft) {
  return Boolean(draft.correctsId || draft.advice.trim() || draft.items.length > 1
    || draft.items.some((item) => item.remedyId !== null || item.potency.trim() || item.dose.trim() || item.duration.trim()))
}

export function readDraft(caseId: string): Draft {
  try {
    const saved = JSON.parse(window.localStorage.getItem(KEY_PREFIX + caseId) ?? 'null') as Draft | null
    if (saved && typeof saved.id === 'string' && Array.isArray(saved.items) && saved.items.length && typeof saved.advice === 'string') return saved
  } catch {
    // An unreadable draft cannot be shown, so start again.
  }
  return emptyDraft()
}

/** Returns false if the browser refused to keep the draft. */
export function keepDraft(caseId: string, draft: Draft) {
  try {
    if (hasContent(draft)) window.localStorage.setItem(KEY_PREFIX + caseId, JSON.stringify(draft))
    else window.localStorage.removeItem(KEY_PREFIX + caseId)
    return true
  } catch {
    return false
  }
}

export function forgetDraft(caseId: string) {
  try {
    window.localStorage.removeItem(KEY_PREFIX + caseId)
  } catch {
    // Nothing was kept if storage is unavailable.
  }
}

/** Newest version of the series this prescription belongs to. */
export function newestVersion(prescriptions: Prescription[], row: Prescription) {
  return prescriptions.reduce((newest, other) => other.seriesId === row.seriesId && other.version > newest.version ? other : newest, row)
}
