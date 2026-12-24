import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { RepertorizationResult, SelectedRubric } from '../../lib/api/client'

const STORAGE_KEY = 'symptom2cure.case-workspace.v1'

/** Natural grade order in every repertory: a higher grade is stronger evidence. */
export const DEFAULT_GRADE_WEIGHTS: Record<number, number> = { 1: 1, 2: 2, 3: 3 }

export interface CaseHistoryEntry {
  id: string
  createdAt: string
  kind: 'symptoms' | 'visit' | 'analysis'
  note?: string
  visitType?: 'first' | 'follow-up'
  visitDate?: string
  chiefComplaint?: string
  duration?: string
  progression?: string
  currentMedications?: string
  allergies?: string
  followUpResponse?: string
  nextReviewDate?: string
  repertoryCode?: string
  rubrics?: SelectedRubric[]
  topRemedies?: string[]
}

export interface PatientCase {
  id: string
  caseLabel: string
  patientCode: string
  age: string
  preferredLanguage: string
  occupation: string
  createdAt: string
  updatedAt: string
  repertoryCode: string
  weights: Record<number, number>
  basket: SelectedRubric[]
  resultsData: RepertorizationResult | null
  history: CaseHistoryEntry[]
}

interface WorkspaceState {
  activeCase: PatientCase
  savedCases: PatientCase[]
}

type CaseUpdater = Partial<PatientCase> | ((current: PatientCase) => Partial<PatientCase>)

interface CaseWorkspaceValue extends WorkspaceState {
  updateActiveCase: (updater: CaseUpdater) => void
  saveActiveCase: () => boolean
  createCase: () => void
  openCase: (caseId: string) => void
}

const CaseWorkspaceContext = createContext<CaseWorkspaceValue | null>(null)

function newId() {
  return globalThis.crypto?.randomUUID?.() ?? `case-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function nextPatientCode(cases: PatientCase[]) {
  const used = new Set(cases.map((row) => row.patientCode.trim().toUpperCase()))
  let sequence = 1
  while (used.has(`P-${String(sequence).padStart(4, '0')}`)) sequence += 1
  return `P-${String(sequence).padStart(4, '0')}`
}

function newCase(patientCode = 'P-0001'): PatientCase {
  const now = new Date().toISOString()
  return {
    id: newId(),
    caseLabel: 'Working case',
    patientCode,
    age: '',
    preferredLanguage: '',
    occupation: '',
    createdAt: now,
    updatedAt: now,
    repertoryCode: 'KENT',
    weights: { ...DEFAULT_GRADE_WEIGHTS },
    basket: [],
    resultsData: null,
    history: [],
  }
}

/** Older saved cases hold the legacy inverted default, so their weights and ranking are wrong. */
function repairLegacyWeights(row: PatientCase): PatientCase {
  const { weights } = row
  if (weights?.[1] !== 3 || weights[2] !== 2 || weights[3] !== 1) return row
  return { ...row, weights: { ...DEFAULT_GRADE_WEIGHTS }, resultsData: null }
}

function readWorkspace(): WorkspaceState {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (saved) {
      const parsed = JSON.parse(saved) as Partial<WorkspaceState>
      if (parsed.activeCase && Array.isArray(parsed.savedCases)) {
        const activeCase = { ...repairLegacyWeights(parsed.activeCase), preferredLanguage: parsed.activeCase.preferredLanguage ?? '', occupation: parsed.activeCase.occupation ?? '' }
        if (!activeCase.patientCode) activeCase.patientCode = nextPatientCode(parsed.savedCases)
        const savedCases = parsed.savedCases.map((row) => ({ ...repairLegacyWeights(row), preferredLanguage: row.preferredLanguage ?? '', occupation: row.occupation ?? '' }))
        return { activeCase, savedCases }
      }
    }
  } catch {
    // Start with a clean in-memory workspace if local browser storage is unavailable.
  }
  return { activeCase: newCase(), savedCases: [] }
}

export function CaseWorkspaceProvider({ children }: { children: ReactNode }) {
  const [workspace, setWorkspace] = useState<WorkspaceState>(readWorkspace)

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(workspace))
    } catch {
      // The active React state still works if storage is full or disabled.
    }
  }, [workspace])

  const updateActiveCase = (updater: CaseUpdater) => {
    setWorkspace((current) => {
      const changes = typeof updater === 'function' ? updater(current.activeCase) : updater
      const activeCase = { ...current.activeCase, ...changes, updatedAt: new Date().toISOString() }
      const savedCases = current.savedCases.some((row) => row.id === activeCase.id)
        ? current.savedCases.map((row) => row.id === activeCase.id ? activeCase : row)
        : current.savedCases
      return { activeCase, savedCases }
    })
  }

  const saveActiveCase = () => {
    const { activeCase } = workspace
    if (!activeCase.caseLabel.trim() || !activeCase.patientCode.trim()) return false
    if (workspace.savedCases.some((row) => row.id !== activeCase.id && row.patientCode.trim().toUpperCase() === activeCase.patientCode.trim().toUpperCase())) return false
    setWorkspace((current) => {
      const exists = current.savedCases.some((row) => row.id === current.activeCase.id)
      const savedCases = exists
        ? current.savedCases.map((row) => row.id === current.activeCase.id ? current.activeCase : row)
        : [current.activeCase, ...current.savedCases]
      return { ...current, savedCases }
    })
    return true
  }

  const createCase = () => setWorkspace((current) => ({ ...current, activeCase: newCase(nextPatientCode([current.activeCase, ...current.savedCases])) }))
  const openCase = (caseId: string) => setWorkspace((current) => {
    const selected = current.savedCases.find((row) => row.id === caseId)
    return selected ? { ...current, activeCase: selected } : current
  })

  const value = useMemo(() => ({ ...workspace, updateActiveCase, saveActiveCase, createCase, openCase }), [workspace])
  return <CaseWorkspaceContext.Provider value={value}>{children}</CaseWorkspaceContext.Provider>
}

export function useCaseWorkspace() {
  const value = useContext(CaseWorkspaceContext)
  if (!value) throw new Error('useCaseWorkspace must be used inside CaseWorkspaceProvider')
  return value
}
