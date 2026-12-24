import { useEffect, useId, useLayoutEffect, useRef, useState, type RefObject } from 'react'
import type { AnalysisCell, AnalysisResult, AnalysisRubric } from '../../lib/api/client'
import { bookLetter, bookName } from './books'

const POPOVER_WIDTH = 272
const EDGE = 8

export const points = (value: number) => value.toFixed(2)

interface EvidenceCellProps {
  cell: AnalysisCell
  rubric: AnalysisRubric
  remedyAbbrev: string
  result: AnalysisResult
  open: boolean
  onOpen: () => void
  onClose: () => void
}

function badgeColour(grade: number, max: number) {
  if (grade === max) return 'bg-terracotta text-paper-50'
  return grade > 1 ? 'bg-cobalt text-paper-50' : 'bg-paper-300 text-ink'
}

function Explanation({ id, anchor, cell, rubric, remedyAbbrev, result }: Omit<EvidenceCellProps, 'open' | 'onOpen' | 'onClose'> & { id: string; anchor: RefObject<HTMLElement | null> }) {
  const box = useRef<HTMLSpanElement>(null)
  const [place, setPlace] = useState({ top: 0, left: 0 })

  // The table scrolls sideways and would cut off an ordinary popover, so this one is fixed to the window.
  useLayoutEffect(() => {
    const move = () => {
      if (!anchor.current || !box.current) return
      const cellBox = anchor.current.getBoundingClientRect()
      const height = box.current.offsetHeight
      const below = cellBox.bottom + height + EDGE <= window.innerHeight
      const left = Math.min(cellBox.left, document.documentElement.clientWidth - POPOVER_WIDTH - EDGE)
      setPlace({ top: below ? cellBox.bottom : Math.max(EDGE, cellBox.top - height), left: Math.max(EDGE, left) })
    }
    move()
    window.addEventListener('scroll', move, true)
    window.addEventListener('resize', move)
    return () => { window.removeEventListener('scroll', move, true); window.removeEventListener('resize', move) }
  }, [anchor])

  const bonus = cell.s - cell.base
  const total = points(cell.s * rubric.importance)
  // The parts are shown rounded, so for example 0.33 × 3 is only about 1.00.
  const exact = points((Number(points(cell.base)) + Number(points(bonus))) * rubric.importance) === total
  return (
    <span ref={box} id={id} role="tooltip" style={{ ...place, width: POPOVER_WIDTH }}
      className="fixed z-50 block rounded-xl border border-archival-dark bg-paper-50 p-3 text-left font-sans text-xs leading-5 text-ink-muted shadow-elevated">
      <span className="block break-words font-serif text-sm font-semibold text-ink">{remedyAbbrev} in {rubric.path}</span>
      {Object.entries(cell.evidence).map(([code, item]) => {
        const weight = result.repertory_weights[code] ?? 1
        const source = rubric.equivalents.find((row) => row.rubric_id === item.rubric_id)
        return (
          <span key={code} className="mt-1 block break-words">
            {bookName(code)}: grade {item.grade} of {item.grade_max} = {points(weight * item.grade / item.grade_max)}{source && ` (from ${source.path})`}
          </span>
        )
      })}
      <span className="mt-1 block">Base, the strongest book: {points(cell.base)}</span>
      <span className="block">Bonus: {points(bonus)}{cell.agree > 1 ? `, because ${cell.agree} books agree` : ', because one book lists it'}</span>
      <span className="mt-1 block border-t border-archival pt-1 font-semibold text-ink">
        ({points(cell.base)} + {points(bonus)}) × importance {rubric.importance} {exact ? '=' : '≈'} {total}
      </span>
    </span>
  )
}

/** One remedy under one rubric. Hover, focus or tap shows how its points were worked out. */
export default function EvidenceCell({ open, onOpen, onClose, ...details }: EvidenceCellProps) {
  const id = useId()
  const holder = useRef<HTMLSpanElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const badges = Object.entries(details.cell.evidence).map(([code, item]) => ({ text: `${bookLetter(code)}${item.grade}`, colour: badgeColour(item.grade, item.grade_max) }))

  const close = useRef(onClose)
  close.current = onClose
  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') close.current() }
    const onPress = (event: PointerEvent) => { if (!holder.current?.contains(event.target as Node)) close.current() }
    window.addEventListener('keydown', onKey)
    window.addEventListener('pointerdown', onPress)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('pointerdown', onPress) }
  }, [open])

  return (
    <span ref={holder} className="inline-block" onMouseEnter={onOpen} onMouseLeave={() => { if (document.activeElement !== button.current) onClose() }}>
      <button ref={button} type="button" onClick={onOpen} onFocus={onOpen} onBlur={onClose} aria-describedby={open ? id : undefined}
        aria-label={`${badges.map((badge) => badge.text).join(' ')}, ${details.remedyAbbrev} in ${details.rubric.path}`}
        className="inline-flex min-h-8 items-center gap-1 rounded-md px-1.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-sage">
        {badges.map((badge) => <span key={badge.text} className={`rounded px-1.5 py-0.5 font-mono text-xs font-bold ${badge.colour}`}>{badge.text}</span>)}
      </button>
      {open && <Explanation id={id} anchor={button} {...details} />}
    </span>
  )
}
