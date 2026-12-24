import { useEffect, useState } from 'react'
import { api, type RemedyIndexItem } from '../../../lib/api/client'
import { ErrorText, inputClass, secondaryButton } from './clinicParts'

const LIMIT = 20
type Result = { query: string; rows: RemedyIndexItem[] | null }

interface RemedySearchProps {
  id: string
  error?: string
  onChoose: (remedy: RemedyIndexItem) => void
}

export default function RemedySearch({ id, error, onChoose }: RemedySearchProps) {
  const [text, setText] = useState('')
  const [result, setResult] = useState<Result | null>(null)
  const [attempt, setAttempt] = useState(0)
  const query = text.trim()
  const searching = query.length >= 2

  useEffect(() => {
    if (!searching) return
    let current = true
    const timer = window.setTimeout(() => {
      api.searchRemedies(query, LIMIT)
        .then((rows) => { if (current) setResult({ query, rows }) })
        .catch(() => { if (current) setResult({ query, rows: null }) })
    }, 250)
    return () => { current = false; window.clearTimeout(timer) }
  }, [query, searching, attempt])

  const shown = searching && result?.query === query ? result : null
  return (
    <div>
      <label htmlFor={id} className="text-xs font-medium text-ink-muted">Remedy</label>
      <input id={id} type="search" autoComplete="off" value={text} onChange={(event) => setText(event.target.value)}
        aria-invalid={Boolean(error)} aria-describedby={`${id}-help ${id}-error`} className={inputClass} />
      <p id={`${id}-help`} role="status" className="mt-1 text-xs text-ink-muted">
        {!searching ? 'Type at least two letters, then choose from the list.'
          : !shown ? 'Searching…'
            : !shown.rows ? 'The remedy list could not be loaded. Check the connection, then search again.'
              : !shown.rows.length ? `No remedy in the list matches “${query}”. Check the spelling or type fewer letters.`
                : shown.rows.length === LIMIT ? `Showing the first ${LIMIT}. Type more letters to narrow the list.`
                  : `${shown.rows.length} found.`}
      </p>
      {shown && !shown.rows && <button type="button" onClick={() => { setResult(null); setAttempt(attempt + 1) }} className={`mt-2 ${secondaryButton}`}>Search again</button>}
      {shown?.rows?.length ? (
        <ul aria-label="Matching remedies" className="mt-2 max-h-60 divide-y divide-ink-border overflow-y-auto border-y border-archival">
          {shown.rows.map((row) => (
            <li key={row.remedy_id}>
              <button type="button" onClick={() => onChoose(row)} className="flex w-full items-baseline justify-between gap-3 px-2 py-2 text-left text-sm hover:bg-paper-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-sage">
                <span className="min-w-0 break-words">{row.full_name}</span>
                <span className="shrink-0 text-xs text-ink-muted">{row.abbreviation}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      <ErrorText id={`${id}-error`}>{error}</ErrorText>
    </div>
  )
}
