import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useCaseWorkspace, type PatientCase } from '../../cases/CaseWorkspaceContext'
import { DEMO_CLINIC_NAME } from '../demoData'

/** Pieces shared by the prescription and billing screens. */

const focusRing = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2'
const button = `rounded-lg px-3.5 py-2.5 text-xs font-semibold disabled:opacity-40 ${focusRing}`
export const primaryButton = `${button} bg-sage text-paper-50 hover:bg-sage-hover`
export const secondaryButton = `${button} border border-archival bg-paper-50 text-ink hover:bg-paper-200`
export const dangerButton = `${button} bg-terracotta text-paper-50`
export const textLink = `rounded text-sm font-medium text-cobalt underline underline-offset-2 ${focusRing}`
export const inputClass = 'mt-1.5 w-full rounded-lg border border-archival bg-paper-50 px-3 py-2.5 text-sm text-ink focus:border-sage focus:outline-none focus-visible:ring-2 focus-visible:ring-sage aria-[invalid=true]:border-terracotta'
export const emptyBox = 'rounded-xl border-2 border-dashed border-archival p-6 text-sm text-ink-muted'

export function newId() {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

const dayFormat = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' })

/** `2026-12-24` as `24 Dec 2026`. */
export function formatDay(day: string) {
  const date = new Date(`${day}T00:00:00Z`)
  return Number.isNaN(date.getTime()) ? day : dayFormat.format(date)
}

export function ErrorText({ id, children }: { id: string; children?: string }) {
  return children ? <p id={id} className="mt-1 text-xs text-terracotta">{children}</p> : null
}

/** Takes the focus when a record opens, so keyboard and screen reader users land on it. */
export function RecordHeading({ children }: { children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => heading.current?.focus(), [])
  return <h2 ref={heading} tabIndex={-1} className="font-serif text-xl font-bold focus:outline-none">{children}</h2>
}

interface ConfirmProps {
  question: ReactNode
  confirmLabel: string
  keepLabel: string
  onConfirm: () => void
  onKeep: () => void
}

export function Confirm({ question, confirmLabel, keepLabel, onConfirm, onKeep }: ConfirmProps) {
  return (
    <div role="group" aria-label={confirmLabel} className="rounded-xl border border-terracotta-border bg-terracotta-light p-4 text-sm leading-6">
      {question}
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" autoFocus onClick={onKeep} className={secondaryButton}>{keepLabel}</button>
        <button type="button" onClick={onConfirm} className={dangerButton}>{confirmLabel}</button>
      </div>
    </div>
  )
}

/** Only saved cases: a record pointing to an unsaved one would lose its patient. */
export function usePatients() {
  const { savedCases } = useCaseWorkspace()
  return (caseId: string): PatientCase | undefined => savedCases.find((row) => row.id === caseId)
}

export function PatientPicker({ path }: { path: string }) {
  const { savedCases } = useCaseWorkspace()
  const [query, setQuery] = useState('')
  const wanted = query.trim().toLowerCase()
  const found = savedCases.filter((row) => `${row.caseLabel} ${row.patientCode}`.toLowerCase().includes(wanted))
  return (
    <section aria-labelledby="picker-heading">
      <h2 id="picker-heading" className="font-serif text-xl font-bold">Choose a patient</h2>
      {savedCases.length ? <>
        <label className="mt-3 block text-xs font-medium text-ink-muted">Name or patient code
          <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} className={inputClass} />
        </label>
        {found.length ? (
          <ul className="mt-4 divide-y divide-ink-border border-y border-archival">
            {found.map((row) => (
              <li key={row.id}>
                <Link to={`/clinic/${path}/${encodeURIComponent(row.id)}`} className={`flex items-baseline justify-between gap-4 px-1 py-3 hover:bg-paper-100 ${focusRing}`}>
                  <span className="min-w-0 break-words font-serif text-lg font-semibold">{row.caseLabel}</span>
                  <span className="shrink-0 text-xs text-ink-muted">{row.patientCode}</span>
                </Link>
              </li>
            ))}
          </ul>
        ) : <p className="mt-4 text-sm text-ink-muted">No saved patient matches “{query.trim()}”.</p>}
      </> : <p className={`mt-4 ${emptyBox}`}>No patients are saved yet. Choose Load demo patients above, or save a case in Case records.</p>}
    </section>
  )
}

export function UnknownPatient() {
  return <p role="alert" className="mt-4 rounded-xl border border-terracotta-border bg-terracotta-light p-4 text-sm">No saved patient was found at this address. Choose one below. If you are working on a new case, save it in Case records first.</p>
}

interface PrintSheetProps {
  label: string
  title: string
  reference: ReactNode
  patient: PatientCase
  demoNote: string
  children: ReactNode
}

/** One A4 page with the letterhead. It is the only part of the screen that prints. */
export function PrintSheet({ label, title, reference, patient, demoNote, children }: PrintSheetProps) {
  return (
    <article aria-label={label} className="mt-5 max-w-3xl border border-archival bg-white p-5 text-sm leading-6 shadow-paper sm:p-8 print:mt-0 print:max-w-none print:border-0 print:px-6 print:py-0 print:leading-[18px] print:shadow-none">
      {/* No page margin, so the browser has no room to print the page address; the padding is the margin. */}
      <style>{'@page { size: A4 portrait; margin: 0 }'}</style>
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-1 border-b-2 border-sage pb-3">
        <p className="font-serif text-xl font-bold text-sage">{DEMO_CLINIC_NAME}</p>
        <p className="font-semibold">{demoNote}</p>
      </header>
      <div className="mt-4 flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="min-w-0 [overflow-wrap:anywhere]">
          <h3 className="font-serif text-lg font-bold">{title}</h3>
          <p>{patient.caseLabel}</p>
          <p className="text-ink-muted">Patient code {patient.patientCode}</p>
        </div>
        <div>{reference}</div>
      </div>
      {children}
    </article>
  )
}
