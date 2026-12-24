import { useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCaseWorkspace } from '../../cases/CaseWorkspaceContext'
import { useClinic } from '../ClinicContext'
import { clinicSections } from '../sections'
import type { Appointment, AppointmentStatus } from '../types'
import AddPatientForm from './AddPatientForm'
import { useToday } from './useToday'

const STATUS_LABEL = { waiting: 'Waiting', 'in-consultation': 'In consultation', done: 'Done' }
const focusClass = 'focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2'
const mainButton = `rounded-lg bg-sage px-3 py-2 text-xs font-semibold text-paper-50 hover:bg-sage-hover disabled:opacity-40 ${focusClass}`
const plainButton = `rounded-lg border border-archival bg-paper-50 px-3 py-2 text-xs font-semibold text-ink hover:bg-paper-200 disabled:opacity-40 ${focusClass}`
const linkClass = `rounded px-1 py-2 text-xs font-semibold text-ink-muted underline underline-offset-2 hover:text-ink ${focusClass}`

interface Problem {
  rowId: string
  text: ReactNode
  /** The list this was about. Once the list changes, the message no longer applies. */
  list: Appointment[]
}

export default function QueuePage() {
  const navigate = useNavigate()
  const { appointments, demoLoaded, updateClinic } = useClinic()
  const { activeCase, savedCases, switchCase } = useCaseWorkspace()
  const [problem, setProblem] = useState<Problem | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const today = useToday()
  const list = appointments.filter((row) => row.date === today).sort((a, b) => a.token - b.token)
  const inConsultation = list.find((row) => row.status === 'in-consultation')

  const patientOf = (caseId: string) => activeCase.id === caseId ? activeCase : savedCases.find((item) => item.id === caseId)
  const describe = (row: Appointment) => `${patientOf(row.caseId)?.caseLabel ?? 'Another patient'} (token ${row.token})`
  const refuse = (row: Appointment, text: ReactNode) => setProblem({ rowId: row.id, text, list: appointments })

  const setStatus = (row: Appointment, status: AppointmentStatus) => updateClinic((current) => ({
    ...current,
    appointments: current.appointments.map((item) => item.id === row.id ? { ...item, status } : item),
  }))

  /** Moves a row on the page. The pressed button disappears, so focus goes to the row. */
  const move = (row: Appointment, status: AppointmentStatus) => {
    setStatus(row, status)
    document.getElementById(`queue-${row.id}`)?.focus()
  }

  const open = (row: Appointment) => {
    if (switchCase(row.caseId)) return true
    refuse(row, <>The case you are working on could not be saved, so nothing was changed. Give it a label and a patient code no other case uses in <Link to="/cases" className="underline underline-offset-2">Case records</Link>, then try again.</>)
    return false
  }

  const openCase = (row: Appointment) => {
    if (open(row)) navigate('/repertory')
  }

  const start = (row: Appointment) => {
    if (inConsultation) return refuse(row, `${describe(inConsultation)} is still in consultation. Mark them done or move them back to waiting, then start this one.`)
    if (!open(row)) return
    setStatus(row, 'in-consultation')
    navigate('/repertory')
  }

  const reopen = (row: Appointment) => {
    if (inConsultation) return refuse(row, `${describe(inConsultation)} is in consultation. Mark them done or move them back to waiting, then reopen this one.`)
    const later = list.find((item) => item.caseId === row.caseId && item.status !== 'done')
    if (later) return refuse(row, `This patient is on the list again as token ${later.token}. Take that entry off the list first, or use it instead.`)
    move(row, 'in-consultation')
  }

  const takeOff = (row: Appointment) => {
    updateClinic((current) => ({ ...current, appointments: current.appointments.filter((item) => item.id !== row.id) }))
    heading.current?.focus()
  }

  return (
    <section aria-labelledby="queue-heading">
      <h1 id="queue-heading" ref={heading} tabIndex={-1} className={`scroll-mt-32 font-serif text-3xl font-bold tracking-tight ${focusClass}`}>Today's patients</h1>
      {list.length ? (
        <ol className="mt-5 divide-y divide-ink-border border-y border-archival">
          {list.map((row) => {
            const patient = patientOf(row.caseId)
            return (
              <li key={row.id} id={`queue-${row.id}`} tabIndex={-1} className={`scroll-mt-32 py-4 ${focusClass}`}>
                <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
                  <span className="w-8 shrink-0 font-serif text-2xl text-sage tabular-nums">{row.token}</span>
                  <div className="min-w-0 flex-1 basis-48 break-words">
                    <p className="font-serif text-lg font-semibold">{patient?.caseLabel ?? 'Case not found'}</p>
                    <p className="text-sm text-ink-muted">{row.reason}</p>
                    <p className={`mt-1 text-xs ${row.status === 'in-consultation' ? 'font-semibold text-sage' : 'text-ink-muted'}`}>{STATUS_LABEL[row.status]}</p>
                  </div>
                  <div className="flex w-full flex-wrap items-center gap-2 lg:w-auto lg:justify-end">
                    {patient && clinicSections.prescription.ready && <Link to={`/clinic/prescription/${encodeURIComponent(row.caseId)}`} className={linkClass}>Prescription</Link>}
                    {patient && clinicSections.billing.ready && <Link to={`/clinic/billing/${encodeURIComponent(row.caseId)}`} className={linkClass}>Billing</Link>}
                    {row.status === 'waiting' && <button key="off" type="button" onClick={() => takeOff(row)} className={plainButton}>Take off list</button>}
                    {row.status === 'in-consultation' && <button key="back" type="button" onClick={() => move(row, 'waiting')} className={plainButton}>Back to waiting</button>}
                    {row.status === 'done' && <button key="reopen" type="button" onClick={() => reopen(row)} className={plainButton}>Back to consultation</button>}
                    <button type="button" disabled={!patient} onClick={() => openCase(row)} className={plainButton}>Open case</button>
                    {row.status === 'waiting' && <button key="start" type="button" disabled={!patient} onClick={() => start(row)} className={mainButton}>Start consultation</button>}
                    {row.status === 'in-consultation' && <button key="done" type="button" onClick={() => move(row, 'done')} className={mainButton}>Mark done</button>}
                  </div>
                </div>
                {problem?.rowId === row.id && problem.list === appointments && <p role="alert" className="mt-3 text-sm text-terracotta">{problem.text}</p>}
              </li>
            )
          })}
        </ol>
      ) : (
        <p className="mt-5 rounded-xl border-2 border-dashed border-archival p-6 text-sm text-ink-muted">
          {demoLoaded ? 'Nobody is on the list for today. Add a patient below, or choose Reset demo to bring the demo patients back for today.' : 'Nobody is on the list yet. Choose Load demo patients to see how the clinic works.'}
        </p>
      )}
      <AddPatientForm today={today} />
    </section>
  )
}
