import type { CaseHistoryEntry, PatientCase } from '../../cases/CaseWorkspaceContext'
import { dayInIndia } from '../dates'

export const isDay = (value: string | undefined): value is string => Boolean(value && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value)))

/** The day of a visit, or '' when an old record has no usable date. */
export function visitDay(visit: CaseHistoryEntry) {
  if (isDay(visit.visitDate)) return visit.visitDate
  const created = new Date(visit.createdAt)
  return Number.isNaN(created.getTime()) ? '' : dayInIndia(created)
}

/**
 * Newest first. New entries go to the front of the history, so for visits on the same day the one
 * entered last comes first. `createdAt` cannot decide this: Case records sets it to noon of the visit day.
 * A visit dated ahead of today counts as today, so a follow-up entered after it still comes first.
 */
export function visitsNewestFirst(row: Pick<PatientCase, 'history'>, today: string) {
  const sortDay = (visit: CaseHistoryEntry) => {
    const day = visitDay(visit)
    return day > today ? today : day
  }
  return (row.history ?? []).filter((entry) => entry.kind === 'visit').sort((a, b) => sortDay(b).localeCompare(sortDay(a)))
}

/** Only the most recent visit decides: an older visit's review date no longer counts. */
export function reviewDay(visits: CaseHistoryEntry[]) {
  const day = visits[0]?.nextReviewDate
  return isDay(day) ? day : null
}

/** Case records leaves unfilled fields blank, so a blank means "not asked": use the last visit that has a value. */
export function carriedForward(visits: CaseHistoryEntry[]) {
  const last = (field: 'chiefComplaint' | 'currentMedications' | 'allergies') => visits.find((visit) => visit[field]?.trim())?.[field] ?? ''
  return { chiefComplaint: last('chiefComplaint'), currentMedications: last('currentMedications'), allergies: last('allergies') }
}

export function daysBetween(from: string, to: string) {
  return Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000)
}

const dayFormat = new Intl.DateTimeFormat('en-IN', { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' })

export function formatDay(day: string) {
  return day ? dayFormat.format(new Date(day)) : 'Date not recorded'
}
