import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useCaseWorkspace } from '../../cases/CaseWorkspaceContext'
import { useClinic } from '../ClinicContext'
import { dayInIndia } from '../dates'
import { highestToken } from '../types'

const fieldClass = 'mt-1.5 w-full rounded-lg border border-archival bg-paper-50 px-3 py-2.5 text-sm text-ink focus:border-sage focus:outline-none focus-visible:ring-2 focus-visible:ring-sage'

export default function AddPatientForm({ today }: { today: string }) {
  const { appointments, lastToken, updateClinic } = useClinic()
  const { savedCases } = useCaseWorkspace()
  const [caseId, setCaseId] = useState('')
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState<{ kind: 'error' | 'added'; text: string } | null>(null)

  const isOnList = (id: string, day: string) => appointments.some((row) => row.date === day && row.caseId === id && row.status !== 'done')

  const add = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const patient = savedCases.find((row) => row.id === caseId)
    // Read the day again: the page may have been open since before midnight.
    const date = dayInIndia()
    if (!patient) return setMessage({ kind: 'error', text: 'Choose a patient from the list.' })
    if (isOnList(caseId, date)) return setMessage({ kind: 'error', text: `${patient.caseLabel} is already on today's list. Finish that entry before adding them again.` })
    if (!reason.trim()) return setMessage({ kind: 'error', text: 'Write a short reason for the visit.' })
    const token = highestToken({ appointments, lastToken }, date) + 1
    updateClinic((current) => ({
      ...current,
      lastToken: { date, token },
      appointments: [...current.appointments, { id: crypto.randomUUID?.() ?? `appointment-${Date.now()}`, caseId, date, token, reason: reason.trim(), status: 'waiting' }],
    }))
    setMessage({ kind: 'added', text: `${patient.caseLabel} is token ${token}.` })
    setCaseId('')
    setReason('')
  }

  if (!savedCases.length) {
    return <p className="mt-8 text-sm text-ink-muted">To add a patient, first save their case in <Link to="/cases" className="underline underline-offset-2">Case records</Link>.</p>
  }

  return (
    <form onSubmit={add} noValidate aria-labelledby="add-patient-heading" className="mt-8">
      <h2 id="add-patient-heading" className="font-serif text-xl font-semibold">Add a patient</h2>
      <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto] sm:items-end">
        <label className="min-w-0 text-xs font-medium text-ink-muted">Saved case
          <select value={caseId} onChange={(event) => { setCaseId(event.target.value); setMessage(null) }} className={fieldClass}>
            <option value="">Choose a patient</option>
            {savedCases.map((row) => {
              const onList = isOnList(row.id, today)
              return <option key={row.id} value={row.id} disabled={onList}>{row.caseLabel}, {row.patientCode}{onList ? ' (already on the list)' : ''}</option>
            })}
          </select>
        </label>
        <label className="min-w-0 text-xs font-medium text-ink-muted">Reason for visit
          <input value={reason} onChange={(event) => { setReason(event.target.value); setMessage(null) }} maxLength={120} className={fieldClass} />
        </label>
        <button type="submit" className="rounded-lg bg-sage px-4 py-3 text-xs font-semibold text-paper-50 hover:bg-sage-hover focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2">Add to today's list</button>
      </div>
      {message && <p role={message.kind === 'error' ? 'alert' : 'status'} className={`mt-3 text-sm ${message.kind === 'error' ? 'text-terracotta' : 'text-sage'}`}>{message.text}</p>}
    </form>
  )
}
