import { useState } from 'react'
import { Stethoscope } from 'lucide-react'
import { Link, Outlet } from 'react-router-dom'
import PageHeader from '../../components/PageHeader'
import { useCaseWorkspace } from '../cases/CaseWorkspaceContext'
import { ClinicProvider, useClinic } from './ClinicContext'
import ClinicNav from './ClinicNav'
import { DEMO_CLINIC_NAME } from './demoData'

const buttonClass = 'rounded-lg px-3 py-2 text-xs font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2'

function DemoControls() {
  const { demoLoaded, loadDemo } = useClinic()
  const [asking, setAsking] = useState(false)
  if (!demoLoaded) return <button type="button" onClick={loadDemo} className={`${buttonClass} bg-sage text-paper-50 hover:bg-sage-hover`}>Load demo patients</button>
  if (!asking) return <button type="button" onClick={() => setAsking(true)} className={`${buttonClass} border border-archival bg-paper-50 text-ink hover:bg-paper-200`}>Reset demo</button>
  return (
    <div role="group" aria-label="Confirm reset" className="flex flex-wrap items-center gap-2 text-xs">
      <span>Undo all changes to the demo patients? Your other cases stay as they are.</span>
      <button type="button" autoFocus onClick={() => setAsking(false)} className={`${buttonClass} border border-archival bg-paper-50`}>Keep changes</button>
      <button type="button" onClick={() => { loadDemo(); setAsking(false) }} className={`${buttonClass} bg-terracotta text-paper-50`}>Reset demo</button>
    </div>
  )
}

function ClinicFrame() {
  const { problem, demoResets } = useClinic()
  const { storageFailed } = useCaseWorkspace()
  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <PageHeader title="Clinic" subtitle={DEMO_CLINIC_NAME} icon={<Stethoscope className="h-5 w-5" />} />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-9">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-archival bg-paper-100 p-3 text-xs leading-5 text-ink-muted print:hidden">
          <p className="max-w-2xl">Demo only. Records stay in this browser. Use made-up patients, never real ones.</p>
          <DemoControls />
        </div>
        {(problem || storageFailed) && (
          <p role="alert" className="mb-6 rounded-xl border border-terracotta-border bg-terracotta-light p-3 text-sm print:hidden">
            {problem === 'unreadable'
              ? 'The clinic records saved in this browser could not be read. They stay untouched until you change something here; loading the demo patients replaces them.'
              : 'This browser could not save your changes, so they will be lost when you close the page. Free up browser storage or leave private browsing, then try again.'}
          </p>
        )}
        <ClinicNav />
        <Outlet key={demoResets} />
        <p className="mt-10 text-xs text-ink-subtle print:hidden"><Link to="/cases" className="underline underline-offset-2">All case records</Link></p>
      </main>
    </div>
  )
}

export default function ClinicLayout() {
  return <ClinicProvider><ClinicFrame /></ClinicProvider>
}
