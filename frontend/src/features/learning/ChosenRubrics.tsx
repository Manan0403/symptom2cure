import type { SelectedRubric } from '../../lib/api/client'

interface ChosenRubricsProps {
  picks: SelectedRubric[]
  /** Leave out to show the list without remove buttons. */
  onRemove?: (rubricId: number) => void
}

export default function ChosenRubrics({ picks, onRemove }: ChosenRubricsProps) {
  if (!picks.length) return <p className="text-sm text-ink-muted">Nothing chosen yet.</p>
  return (
    <ul className="divide-y divide-ink-border border-y border-archival" aria-label="Rubrics you chose">
      {picks.map((row) => (
        <li key={row.rubric_id} className="flex items-start justify-between gap-3 py-2.5 text-sm">
          <span className="min-w-0 break-words">{row.path}</span>
          {onRemove && (
            <button type="button" onClick={() => onRemove(row.rubric_id)} aria-label={`Remove ${row.path}`}
              className="shrink-0 rounded text-xs text-ink-muted underline underline-offset-2 hover:text-terracotta focus:outline-none focus-visible:ring-2 focus-visible:ring-sage">
              Remove
            </button>
          )}
        </li>
      ))}
    </ul>
  )
}
