import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useCaseWorkspace } from '../cases/CaseWorkspaceContext'
import { dayInIndia } from './dates'
import { demoCases, withDemoRecords } from './demoData'
import { forgetDraft } from './prescription/draft'
import type { ClinicState } from './types'

const STORAGE_KEY = 'symptom2cure.clinic.v1'
const EMPTY: ClinicState = { version: 1, demoLoaded: false, appointments: [], prescriptions: [], bills: [], lastReceiptNo: 0 }

export type ClinicProblem = 'unreadable' | 'not-saved' | null

interface ClinicValue extends ClinicState {
  problem: ClinicProblem
  updateClinic: (updater: (current: ClinicState) => ClinicState) => void
  /** Adds the made-up patients, or puts them back to their starting state. */
  loadDemo: () => void
  /** Goes up with each demo reset, so open screens can start again without what was typed before. */
  demoResets: number
}

const ClinicContext = createContext<ClinicValue | null>(null)

function readClinic(): { state: ClinicState; problem: ClinicProblem } {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (!saved) return { state: EMPTY, problem: null }
    const parsed = JSON.parse(saved) as ClinicState
    const valid = parsed?.version === 1 && Number.isInteger(parsed.lastReceiptNo)
      && [parsed.appointments, parsed.prescriptions, parsed.bills].every(Array.isArray)
    return valid ? { state: parsed, problem: null } : { state: EMPTY, problem: 'unreadable' }
  } catch {
    return { state: EMPTY, problem: 'unreadable' }
  }
}

export function ClinicProvider({ children }: { children: ReactNode }) {
  const { replaceCases } = useCaseWorkspace()
  const [initial] = useState(readClinic)
  const [state, setState] = useState(initial.state)
  const [problem, setProblem] = useState(initial.problem)
  const [demoResets, setDemoResets] = useState(0)
  const latest = useRef(initial.state)

  // Another tab saved clinic records. Take them over, so the next change here does not erase them.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key !== STORAGE_KEY) return
      const next = readClinic()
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
    const updateClinic = (updater: (current: ClinicState) => ClinicState) => {
      latest.current = updater(latest.current)
      setState(latest.current)
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(latest.current))
        setProblem(null)
      } catch {
        setProblem('not-saved')
      }
    }
    const loadDemo = () => {
      const today = dayInIndia()
      const cases = demoCases(today)
      cases.forEach((row) => forgetDraft(row.id))
      replaceCases(cases)
      updateClinic((current) => withDemoRecords(current, today))
      setDemoResets((count) => count + 1)
    }
    return { ...state, problem, updateClinic, loadDemo, demoResets }
  }, [state, problem, demoResets, replaceCases])

  return <ClinicContext.Provider value={value}>{children}</ClinicContext.Provider>
}

export function useClinic() {
  const value = useContext(ClinicContext)
  if (!value) throw new Error('useClinic must be used inside ClinicProvider')
  return value
}
