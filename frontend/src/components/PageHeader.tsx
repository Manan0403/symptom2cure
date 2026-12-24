import { type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import PathwaySwitch from '../features/pathway/PathwaySwitch'

export function Disclaimer() {
  return (
    <div role="note" aria-label="Medical disclaimer" className="border-b border-terracotta/20 bg-terracotta-light/50 px-3 py-1.5 text-center text-[10px] sm:text-xs">
      Study and reference tool only. It does not diagnose, prescribe, or replace professional medical care.
    </div>
  )
}

/** Shared header for the clinic and learning screens. */
export default function PageHeader({ title, subtitle, icon }: { title: string; subtitle: string; icon: ReactNode }) {
  return (
    <header className="sticky top-0 z-30 border-b border-archival bg-paper/95 backdrop-blur-md print:hidden">
      <Disclaimer />
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sage text-paper-50">{icon}</span>
          <div className="min-w-0"><p className="truncate font-serif text-lg font-bold">{title}</p><p className="hidden text-xs text-ink-subtle sm:block">{subtitle}</p></div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Link to="/repertory" className="rounded-lg border border-archival bg-paper-100 px-3 py-1.5 text-xs font-medium hover:bg-paper-200">Repertory</Link>
          <PathwaySwitch />
        </div>
      </div>
    </header>
  )
}
