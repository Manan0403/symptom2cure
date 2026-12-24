import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { RepertorizationResult, SelectedRubric } from '../../lib/api/client'
import { readSetup, type CombinedSetup } from '../analysis/combinedCase'

// Practitioners keep the original key, so cases saved before the two pathways still open.
export const CASE_STORAGE_KEYS = {
  practice: 'symptom2cure.case-workspace.v1',
  learning: 'symptom2cure.case-workspace.learning.v1',
}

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
  /** How the patient is since the last visit. Missing on visits recorded before this was asked. */
  followUpOutcome?: 'better' | 'same' | 'worse'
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
  /** Settings of the combined ranking. Missing until it is first used, and on older cases. */
  combined?: CombinedSetup
}

interface WorkspaceState {
  activeCase: PatientCase
  savedCases: PatientCase[]
}

type CaseUpdater = Partial<PatientCase> | ((current: PatientCase) => Partial<PatientCase>)

interface CaseWorkspaceValue extends WorkspaceState {
  updateActiveCase: (updater: CaseUpdater) => void
  saveActiveCase: () => boolean
  /** Changes one case by id, whether or not it is the working case. Does nothing if it does not exist. */
  updateCase: (caseId: string, updater: (current: PatientCase) => Partial<PatientCase>) => void
  createCase: () => void
  openCase: (caseId: string) => void
  /** Saves the working case first. Returns false, and changes nothing, if it cannot be saved or the case is missing. */
  switchCase: (caseId: string) => boolean
  /** Adds these cases, or puts them back, matching by id. Every other case stays as it is. */
  replaceCases: (rows: PatientCase[]) => void
  /** The browser refused to save, so changes are lost when the page closes. */
  storageFailed: boolean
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

export function newCase(patientCode = 'P-0001'): PatientCase {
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

/** True when the working case holds something that would be lost by opening another one. */
export function hasCaseWork(row: PatientCase) {
  return Boolean(row.caseLabel !== 'Working case' || row.age.trim() || row.preferredLanguage.trim() || row.occupation.trim() || row.history.length || row.basket.length || row.combined?.otherRubrics.length)
}

function readWorkspace(storageKey: string): WorkspaceState {
  try {
    const saved = window.localStorage.getItem(storageKey)
    if (saved) {
      const parsed = JSON.parse(saved) as Partial<WorkspaceState>
      if (parsed.activeCase && Array.isArray(parsed.savedCases)) {
        const activeCase = { ...repairLegacyWeights(parsed.activeCase), preferredLanguage: parsed.activeCase.preferredLanguage ?? '', occupation: parsed.activeCase.occupation ?? '', combined: readSetup(parsed.activeCase.combined) }
        if (!activeCase.patientCode) activeCase.patientCode = nextPatientCode(parsed.savedCases)
        const savedCases = parsed.savedCases.map((row) => ({ ...repairLegacyWeights(row), preferredLanguage: row.preferredLanguage ?? '', occupation: row.occupation ?? '', combined: readSetup(row.combined) }))
        return { activeCase, savedCases }
      }
    }
  } catch {
    // Start with a clean in-memory workspace if local browser storage is unavailable.
  }
  return { activeCase: newCase(), savedCases: [] }
}

export function CaseWorkspaceProvider({ storageKey, children }: { storageKey: string; children: ReactNode }) {
  const [workspace, setWorkspace] = useState<WorkspaceState>(() => readWorkspace(storageKey))
  const [storageFailed, setStorageFailed] = useState(false)

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(workspace))
      setStorageFailed(false)
    } catch {
      // The active React state still works if storage is full or disabled.
      setStorageFailed(true)
    }
  }, [workspace, storageKey])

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

  const updateCase = useCallback((caseId: string, updater: (current: PatientCase) => Partial<PatientCase>) => setWorkspace((current) => {
    const change = (row: PatientCase) => row.id === caseId ? { ...row, ...updater(row), updatedAt: new Date().toISOString() } : row
    const activeCase = change(current.activeCase)
    // The working case is the newest copy, so its saved copy follows it.
    return { activeCase, savedCases: current.savedCases.map((row) => row.id === activeCase.id ? activeCase : change(row)) }
  }), [])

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

  const switchCase = (caseId: string) => {
    if (workspace.activeCase.id === caseId) return true
    if (!workspace.savedCases.some((row) => row.id === caseId)) return false
    if (hasCaseWork(workspace.activeCase) && !saveActiveCase()) return false
    openCase(caseId)
    return true
  }

  const replaceCases = useCallback((rows: PatientCase[]) => setWorkspace((current) => {
    const replacement = new Map(rows.map((row) => [row.id, row]))
    return {
      activeCase: replacement.get(current.activeCase.id) ?? current.activeCase,
      savedCases: [...current.savedCases.filter((row) => !replacement.has(row.id)), ...rows],
    }
  }), [])

  const value = useMemo(() => ({ ...workspace, storageFailed, updateActiveCase, updateCase, saveActiveCase, createCase, openCase, switchCase, replaceCases }), [workspace, storageFailed, updateCase, replaceCases])
  return <CaseWorkspaceContext.Provider value={value}>{children}</CaseWorkspaceContext.Provider>
}

export function useCaseWorkspace() {
  const value = useContext(CaseWorkspaceContext)
  if (!value) throw new Error('useCaseWorkspace must be used inside CaseWorkspaceProvider')
  return value
}
