import { useEffect, useRef, useState } from 'react'
import { Check, ChevronRight, Plus } from 'lucide-react'
import { api, type Rubric } from '../lib/api/client'

interface RubricTreeNodeProps {
  rubric: Rubric
  /** 1 = main rubric directly under the chapter. */
  level: number
  repertoryCode: string
  selectedRubricIds: number[]
  onAddRubric: (rubricId: number) => void
  onRemoveRubric: (rubricId: number) => void
}

/** One rubric row that loads its own sub-rubrics when opened, to whatever depth the book has. */
export default function RubricTreeNode(props: RubricTreeNodeProps) {
  const { rubric, level, repertoryCode, selectedRubricIds, onAddRubric, onRemoveRubric } = props
  const [expanded, setExpanded] = useState(false)
  const [children, setChildren] = useState<Rubric[] | null>(null)
  const [failed, setFailed] = useState(false)
  const mounted = useRef(true)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  const loadChildren = async () => {
    setFailed(false)
    try {
      const rows = await api.children(rubric.rubric_id, repertoryCode)
      if (mounted.current) setChildren(rows)
    } catch (err) {
      console.error('Failed to load sub-rubrics:', err)
      if (mounted.current) setFailed(true)
    }
  }

  const toggle = () => {
    if (!expanded && children === null) void loadChildren()
    setExpanded(!expanded)
  }

  const isMain = level === 1
  const isSelected = selectedRubricIds.includes(rubric.rubric_id)
  const label = (
    <span className={`min-w-0 break-words ${isMain ? 'font-serif font-medium text-ink' : 'font-sans text-ink-muted'}`}>
      {rubric.name}
    </span>
  )

  return (
    <li className="space-y-1">
      <div
        className={`rounded-lg border transition-colors flex items-start justify-between gap-1.5 text-xs ${isMain ? 'p-2' : 'px-1.5 py-1'} ${
          expanded ? 'bg-paper-100 border-archival-dark' : 'border-transparent hover:border-archival hover:bg-paper-100/60'
        }`}
      >
        {rubric.has_children ? (
          <button
            type="button"
            onClick={toggle}
            aria-expanded={expanded}
            title={rubric.path}
            className="flex-1 min-w-0 flex items-start gap-1 text-left"
          >
            <ChevronRight className={`mt-px w-3.5 h-3.5 shrink-0 transition-transform ${expanded ? 'rotate-90 text-sage' : 'text-ink-subtle'}`} />
            {label}
            {isMain && <span className="text-[10px] text-ink-subtle font-mono bg-paper-200 px-1 rounded shrink-0">sub</span>}
          </button>
        ) : (
          <div title={rubric.path} className={`flex-1 min-w-0 flex ${isMain ? '' : 'pl-[18px]'}`}>{label}</div>
        )}

        <button
          type="button"
          onClick={() => (isSelected ? onRemoveRubric : onAddRubric)(rubric.rubric_id)}
          aria-label={`${isSelected ? 'Remove' : 'Add'} ${rubric.path}`}
          title={isSelected ? 'Remove from basket' : 'Add rubric to basket'}
          className={`shrink-0 flex items-center gap-1 px-1.5 py-0.5 text-[11px] font-mono border rounded transition-colors ${
            isSelected
              ? 'text-sage bg-sage-light border-sage/40 hover:text-terracotta hover:border-terracotta/40'
              : 'text-ink-muted hover:text-ink bg-paper-100 hover:bg-paper-200 border-archival'
          }`}
        >
          {isSelected ? <Check className="w-3 h-3" /> : <Plus className="w-3 h-3" />}
          {isMain && <span>{isSelected ? 'Added' : 'Add'}</span>}
        </button>
      </div>

      {expanded && (
        <div className="ml-2 pl-1.5 border-l-2 border-sage/40">
          {failed ? (
            <div role="alert" className="py-1 text-[11px] text-terracotta">
              Couldn't load sub-rubrics.{' '}
              <button type="button" onClick={() => void loadChildren()} className="underline font-medium">Try again</button>
            </div>
          ) : children === null ? (
            <div role="status" className="py-1 text-[11px] text-ink-subtle font-mono">Loading…</div>
          ) : (
            <ul className="space-y-1">
              {children.map((child) => (
                <RubricTreeNode key={child.rubric_id} {...props} rubric={child} level={level + 1} />
              ))}
            </ul>
          )}
        </div>
      )}
    </li>
  )
}
