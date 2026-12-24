import { Circle, Equal, TrendingDown, TrendingUp } from 'lucide-react'
import type { CaseHistoryEntry } from '../../cases/CaseWorkspaceContext'
import { formatDay, visitDay } from './visits'

const OUTCOMES = {
  better: { label: 'Better', Icon: TrendingUp, className: 'text-sage' },
  same: { label: 'Same', Icon: Equal, className: 'text-ink' },
  worse: { label: 'Worse', Icon: TrendingDown, className: 'text-terracotta' },
}

/** Oldest to newest. Each result has its own word and sign, so it reads without colour. */
export default function OutcomeHistory({ visits, name }: { visits: CaseHistoryEntry[]; name: string }) {
  return (
    <ol aria-label={`How ${name} has been, oldest visit first`} className="mt-3 flex flex-wrap gap-x-6 gap-y-3">
      {[...visits].reverse().map((visit) => {
        const outcome = visit.followUpOutcome && OUTCOMES[visit.followUpOutcome]
        const { label, Icon, className } = outcome || { label: visit.visitType === 'first' ? 'First visit' : 'Not recorded', Icon: Circle, className: 'text-ink-muted' }
        return (
          <li key={visit.id} className="text-xs">
            <span className={`flex items-center gap-1.5 font-semibold ${className}`}><Icon aria-hidden="true" className="h-3.5 w-3.5" />{label}</span>
            <span className="mt-0.5 block text-ink-muted">{formatDay(visitDay(visit))}</span>
          </li>
        )
      })}
    </ol>
  )
}
