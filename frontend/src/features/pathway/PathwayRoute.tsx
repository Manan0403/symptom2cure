import { type ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { usePathway, type Pathway } from './PathwayContext'

/** Clinic screens open only on the practice side and learning screens only on the learning side. */
export default function PathwayRoute({ pathway, children }: { pathway: Pathway; children: ReactNode }) {
  const current = usePathway().pathway
  return current === pathway ? <>{children}</> : <Navigate to="/" replace />
}
