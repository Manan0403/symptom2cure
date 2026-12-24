import { useEffect, useRef, useState } from 'react'
import ChapterNavigator from '../../components/ChapterNavigator'
import { api, type Rubric, type SelectedRubric } from '../../lib/api/client'
import { textLink } from './ui'

interface RubricPickerProps {
  picks: SelectedRubric[]
  onAdd: (rubric: SelectedRubric) => void
  onRemove: (rubricId: number) => void
}

type SearchState = { status: 'loading' | 'error' } | { status: 'ready'; rows: Rubric[] }

/** Search Kent, or browse it chapter by chapter. The parent keeps the chosen rubrics. */
export default function RubricPicker({ picks, onAdd, onRemove }: RubricPickerProps) {
  const [query, setQuery] = useState('')
  const [search, setSearch] = useState<SearchState>({ status: 'loading' })
  const [retry, setRetry] = useState(0)
  const [addFailed, setAddFailed] = useState(false)
  const mounted = useRef(true)
  const text = query.trim()
  const searching = text.length > 1
  const pickedIds = picks.map((row) => row.rubric_id)

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    if (!searching) return
    let current = true
    setSearch({ status: 'loading' })
    const timer = setTimeout(async () => {
      try {
        const rows = await api.searchRubrics(text, 40)
        // A whole chapter is not a symptom, and the chapter list does not offer it either.
        if (current) setSearch({ status: 'ready', rows: rows.filter((row) => row.depth !== 0) })
      } catch {
        if (current) setSearch({ status: 'error' })
      }
    }, 300)
    return () => { current = false; clearTimeout(timer) }
  }, [text, searching, retry])

  // The chapter list gives only an id, so the full path is read from the API.
  const addById = async (rubricId: number) => {
    setAddFailed(false)
    try {
      const rubric = await api.rubric(rubricId)
      if (mounted.current) onAdd(rubric)
    } catch {
      if (mounted.current) setAddFailed(true)
    }
  }

  return (
    <section aria-label="Find a rubric" className="min-w-0">
      <label htmlFor="rubric-search" className="text-sm font-semibold">Search Kent, or browse the chapters below</label>
      <input id="rubric-search" type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="For example: itching night"
        className="mt-2 w-full rounded-lg border border-archival-dark bg-paper-50 px-3 py-2.5 text-sm placeholder:text-ink-subtle focus:outline-none focus-visible:ring-2 focus-visible:ring-sage" />
      {addFailed && <p role="alert" className="mt-2 text-sm text-terracotta">That rubric could not be added. Check your connection, then press Add again.</p>}

      {searching && (
        <div className="mt-3 h-[520px] overflow-y-auto border-y border-archival" aria-live="polite">
          {search.status === 'loading' && <p className="py-4 text-sm text-ink-muted">Searching…</p>}
          {search.status === 'error' && (
            <p role="alert" className="py-4 text-sm text-terracotta">
              The search did not work. Check your connection. <button type="button" onClick={() => setRetry((count) => count + 1)} className={textLink}>Search again</button>
            </p>
          )}
          {search.status === 'ready' && !search.rows.length && <p className="py-4 text-sm text-ink-muted">Nothing in Kent matches these words. Try fewer words, or clear the search to browse.</p>}
          {search.status === 'ready' && search.rows.length > 0 && (
            <ul className="divide-y divide-ink-border" aria-label="Search results">
              {search.rows.map((row) => {
                const picked = pickedIds.includes(row.rubric_id)
                return (
                  <li key={row.rubric_id} className="flex items-start justify-between gap-3 py-2.5 pr-2 text-sm">
                    <span className="min-w-0 break-words">{row.path}</span>
                    <button type="button" onClick={() => picked ? onRemove(row.rubric_id) : onAdd(row)} aria-label={`${picked ? 'Remove' : 'Add'} ${row.path}`}
                      className={`shrink-0 rounded border px-2.5 py-1 text-xs font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage ${picked ? 'border-sage-border bg-sage-light text-sage' : 'border-archival bg-paper-100 hover:bg-paper-200'}`}>
                      {picked ? 'Added' : 'Add'}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
      {/* Hidden rather than removed, so the open chapters are still open after a search. */}
      <div className={searching ? 'hidden' : 'mt-3'}>
        <ChapterNavigator repertoryCode="KENT" selectedRubricIds={pickedIds} onAddRubric={(id) => void addById(id)} onRemoveRubric={onRemove} />
      </div>
    </section>
  )
}
