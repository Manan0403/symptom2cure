import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'

export type Pathway = 'practice' | 'learning'

export const PATHWAYS: Record<Pathway, { label: string; home: string; homeLabel: string }> = {
  practice: { label: 'I practise', home: '/clinic', homeLabel: 'Clinic' },
  learning: { label: "I'm learning", home: '/learn', homeLabel: 'Learn' },
}

const STORAGE_KEY = 'symptom2cure.pathway.v1'

interface PathwayValue {
  pathway: Pathway | null
  choosePathway: (pathway: Pathway) => void
}

const PathwayContext = createContext<PathwayValue | null>(null)

function readPathway(): Pathway | null {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    return saved === 'practice' || saved === 'learning' ? saved : null
  } catch {
    return null
  }
}

/** Remembers which side of the product this browser uses. It is a preference, not a licence check. */
export function PathwayProvider({ children }: { children: ReactNode }) {
  const [pathway, setPathway] = useState<Pathway | null>(readPathway)

  const value = useMemo(() => ({
    pathway,
    choosePathway: (next: Pathway) => {
      setPathway(next)
      try {
        window.localStorage.setItem(STORAGE_KEY, next)
      } catch {
        // The choice still applies until the page is closed.
      }
    },
  }), [pathway])

  return <PathwayContext.Provider value={value}>{children}</PathwayContext.Provider>
}

export function usePathway() {
  const value = useContext(PathwayContext)
  if (!value) throw new Error('usePathway must be used inside PathwayProvider')
  return value
}
