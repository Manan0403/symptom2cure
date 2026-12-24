import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCaseWorkspace } from '../../cases/CaseWorkspaceContext'
import { useClinic } from '../ClinicContext'
import { dayInIndia } from '../dates'

const STATUS_LABEL = { waiting: 'Waiting', 'in-consultation': 'In consultation', done: 'Done' }

/** Today's list. P7.1 adds moving patients through it. */
export default function QueuePage() {
  const navigate = useNavigate()
  const { appointments, demoLoaded } = useClinic()
  const { activeCase, savedCases, switchCase } = useCaseWorkspace()
  const [message, setMessage] = useState('')
  const today = dayInIndia()
  const list = appointments.filter((row) => row.date === today).sort((a, b) => a.token - b.token)

  const open = (caseId: string) => {
    if (switchCase(caseId)) navigate('/repertory')
    else setMessage('Your current case has unsaved work. Give it a label and a unique patient code in Case records, then try again.')
  }

  return (
    <section aria-labelledby="queue-heading">
      <h1 id="queue-heading" className="font-serif text-3xl font-bold tracking-tight">Today's patients</h1>
      {message && <p role="alert" className="mt-3 text-sm text-terracotta">{message}</p>}
      {list.length ? (
        <ol className="mt-5 divide-y divide-ink-border border-y border-archival">
          {list.map((row) => {
            const patient = activeCase.id === row.caseId ? activeCase : savedCases.find((item) => item.id === row.caseId)
            return (
              <li key={row.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4">
                <span className="w-8 font-serif text-2xl text-sage tabular-nums">{row.token}</span>
                <div className="min-w-0 flex-1 basis-48">
                  <p className="font-serif text-lg font-semibold">{patient?.caseLabel ?? 'Case not found'}</p>
                  <p className="text-sm text-ink-muted">{row.reason}</p>
                </div>
                <span className="text-xs text-ink-muted">{STATUS_LABEL[row.status]}</span>
                <button type="button" disabled={!patient} onClick={() => open(row.caseId)} className="rounded-lg bg-sage px-3 py-2 text-xs font-semibold text-paper-50 hover:bg-sage-hover disabled:opacity-40">Open case</button>
              </li>
            )
          })}
        </ol>
      ) : (
        <p className="mt-5 rounded-xl border-2 border-dashed border-archival p-6 text-sm text-ink-muted">
          {demoLoaded ? 'Nobody is on the list for today. Choose Reset demo to bring the demo patients back for today.' : 'Nobody is on the list yet. Choose Load demo patients to see how the clinic works.'}
        </p>
      )}
    </section>
  )
}
