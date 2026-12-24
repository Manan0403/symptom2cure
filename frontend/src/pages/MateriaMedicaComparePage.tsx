import { FormEvent, useEffect, useState } from 'react'
import { ArrowLeft, BookOpen, ChevronRight, LoaderCircle, Search } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api, type MMBook, type MMCompareRow, type RemedyIndexItem } from '../lib/api/client'

type Mode = 'remedies' | 'books'

export default function MateriaMedicaComparePage() {
  const [mode, setMode] = useState<Mode>('remedies')
  const [query, setQuery] = useState('')
  const [matches, setMatches] = useState<RemedyIndexItem[]>([])
  const [selected, setSelected] = useState<RemedyIndexItem[]>([])
  const [books, setBooks] = useState<MMBook[]>([])
  const [bookCode, setBookCode] = useState('BOERICKE_MM')
  const [selectedBooks, setSelectedBooks] = useState<string[]>(['BOERICKE_MM'])
  const [rows, setRows] = useState<MMCompareRow[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.mmBooks().then(setBooks).catch(() => setError('The book list could not be loaded.'))
  }, [])

  async function findRemedies(event: FormEvent) {
    event.preventDefault()
    if (!query.trim()) return
    setError('')
    try {
      setMatches(await api.searchRemedies(query.trim(), 30))
    } catch {
      setError('Remedies could not be found. Check the database connection and try again.')
    }
  }

  function toggleRemedy(remedy: RemedyIndexItem) {
    setSelected((current) => current.some((item) => item.remedy_id === remedy.remedy_id)
      ? current.filter((item) => item.remedy_id !== remedy.remedy_id)
      : current.length < (mode === 'remedies' ? 3 : 1) ? [...current, remedy] : current)
    setRows([])
  }

  async function compare() {
    setError('')
    setRows([])
    if (!selected.length) {
      setError('Find and select at least one remedy first.')
      return
    }
    if (mode === 'books' && !selectedBooks.length) {
      setError('Select at least one book to compare.')
      return
    }
    setLoading(true)
    try {
      const result = mode === 'remedies'
        ? await api.compareMM({ remedies: selected.map((item) => item.remedy_id), book: bookCode })
        : await api.compareMM({ remedy: selected[0].remedy_id, books: selectedBooks })
      setRows(result)
    } catch {
      setError('The comparison could not be loaded. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const sectionKeys = [...new Set(rows.map((row) => row.section_key).filter((key): key is string => Boolean(key)))]
  const booksToShow = mode === 'books' ? selectedBooks : [bookCode]
  const resultsExist = rows.length > 0

  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <header className="sticky top-0 z-30 border-b border-archival bg-paper/95 backdrop-blur-md">
        <div role="note" aria-label="Medical disclaimer" className="border-b border-terracotta/20 bg-terracotta-light/50 px-3 py-1.5 text-center text-[10px] sm:text-xs">
          Study and reference tool only. It does not diagnose, prescribe, or replace professional medical care.
        </div>
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link to="/materia-medica" className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sage text-paper-50"><BookOpen className="h-5 w-5" /></span>
            <span className="truncate font-serif text-lg font-bold sm:text-xl">Compare source texts</span>
          </Link>
          <div className="flex shrink-0 items-center gap-2">
            <Link to="/cases" className="rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium hover:bg-paper-200">Case records</Link>
            <Link to="/repertory" className="rounded-lg border border-sage bg-sage px-3 py-2 text-xs font-medium text-paper-50 hover:bg-sage-hover">Return to active case</Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-10">
        <Link to="/materia-medica" className="inline-flex items-center gap-2 text-sm text-ink-muted hover:text-ink"><ArrowLeft className="h-4 w-4" /> Library</Link>
        <section className="mt-5 max-w-3xl">
          <p className="font-mono text-xs uppercase tracking-widest text-sage">Study side by side</p>
          <h1 className="mt-2 font-serif text-3xl font-bold tracking-tight sm:text-4xl">Compare monographs</h1>
          <p className="mt-3 text-sm leading-6 text-ink-muted">Align source sections across remedies or compare one remedy across books. Missing entries and sections are marked clearly.</p>
        </section>

        <div className="mt-6 flex flex-wrap gap-2" role="tablist" aria-label="Comparison mode">
          <button type="button" role="tab" aria-selected={mode === 'remedies'} onClick={() => { setMode('remedies'); setRows([]) }} className={`rounded-lg border px-3 py-2 text-xs font-medium ${mode === 'remedies' ? 'border-sage bg-sage text-paper-50' : 'border-archival bg-paper-50 text-ink-muted'}`}>Compare remedies</button>
          <button type="button" role="tab" aria-selected={mode === 'books'} onClick={() => { setMode('books'); setSelected((current) => current.slice(0, 1)); setRows([]) }} className={`rounded-lg border px-3 py-2 text-xs font-medium ${mode === 'books' ? 'border-sage bg-sage text-paper-50' : 'border-archival bg-paper-50 text-ink-muted'}`}>Compare books</button>
        </div>

        <section className="mt-4 grid gap-5 lg:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="min-w-0 rounded-2xl border border-archival bg-paper-50 p-4 shadow-paper sm:p-5">
            <form onSubmit={findRemedies} className="flex flex-col gap-2 sm:flex-row">
              <label htmlFor="compare-remedy-search" className="sr-only">Find a remedy</label>
              <input id="compare-remedy-search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search remedy name or abbreviation"
                className="min-w-0 flex-1 rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm outline-none focus:border-sage focus:ring-2 focus:ring-sage/20" />
              <button type="submit" className="inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-archival bg-paper-100 px-4 text-sm font-medium hover:bg-paper-200"><Search className="h-4 w-4" /> Find remedies</button>
            </form>

            {matches.length > 0 && <ul aria-label="Remedy search results" className="mt-3 max-h-56 divide-y divide-archival overflow-y-auto rounded-xl border border-archival">
              {matches.map((remedy) => {
                const chosen = selected.some((item) => item.remedy_id === remedy.remedy_id)
                const limitReached = !chosen && selected.length >= (mode === 'remedies' ? 3 : 1)
                return <li key={remedy.remedy_id}>
                  <button type="button" disabled={limitReached} onClick={() => toggleRemedy(remedy)} className="flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left text-sm hover:bg-paper-100 disabled:opacity-40">
                    <span className="min-w-0"><span className="font-semibold">{remedy.abbreviation}</span><span className="ml-2 text-ink-muted">{remedy.full_name}</span></span>
                    <span className={`shrink-0 rounded px-2 py-1 text-[10px] ${chosen ? 'bg-sage text-paper-50' : 'bg-paper-200 text-ink-muted'}`}>{chosen ? 'Selected' : 'Add'}</span>
                  </button>
                </li>
              })}
            </ul>}
            {query.trim() && matches.length === 0 && <p className="mt-3 rounded-lg bg-paper-100 p-3 text-xs text-ink-muted">Search for a remedy, then select it to compare.</p>}

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-ink-muted">Selected ({selected.length}/{mode === 'remedies' ? 3 : 1}):</span>
              {selected.map((remedy) => <button key={remedy.remedy_id} onClick={() => toggleRemedy(remedy)} className="rounded-full border border-sage-border bg-sage-light px-3 py-1.5 text-xs text-sage">{remedy.abbreviation} ×</button>)}
              {selected.length === 0 && <span className="text-xs text-ink-subtle">None yet</span>}
            </div>
          </div>

          <aside className="rounded-2xl border border-archival bg-paper-100 p-4">
            {mode === 'remedies' ? <label className="text-xs font-semibold text-ink-muted">Book to compare
              <select value={bookCode} onChange={(event) => { setBookCode(event.target.value); setRows([]) }} className="mt-1 block min-h-10 w-full rounded-lg border border-archival bg-paper-50 px-3 text-sm focus:border-sage focus:outline-none focus:ring-2 focus:ring-sage/20">
                {books.map((book) => <option key={book.code} value={book.code} disabled={book.monograph_count === 0}>{book.title}{book.monograph_count === 0 ? ' (in preparation)' : ''}</option>)}
              </select>
            </label> : <fieldset>
              <legend className="text-xs font-semibold text-ink-muted">Books to compare</legend>
              <div className="mt-2 space-y-2">
                {books.map((book) => <label key={book.code} className="flex items-start gap-2 rounded-lg border border-archival bg-paper-50 p-2.5 text-xs">
                  <input type="checkbox" checked={selectedBooks.includes(book.code)} onChange={(event) => {
                    setSelectedBooks((current) => event.target.checked ? [...current, book.code] : current.filter((code) => code !== book.code))
                    setRows([])
                  }} className="mt-0.5 accent-sage" />
                  <span><span className="block font-medium">{book.title}</span><span className="text-ink-subtle">{book.monograph_count ? `${book.monograph_count} entries` : 'In preparation'}</span></span>
                </label>)}
              </div>
            </fieldset>}
            <button type="button" onClick={compare} disabled={loading || selected.length === 0} className="mt-4 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-lg bg-sage px-4 py-2.5 text-sm font-semibold text-paper-50 hover:bg-sage-hover disabled:opacity-50">
              {loading ? <LoaderCircle className="h-4 w-4 animate-spin" /> : null} Compare
            </button>
          </aside>
        </section>

        {error && <div role="alert" className="mt-4 rounded-xl border border-terracotta-border bg-terracotta-light p-4 text-sm">{error}</div>}

        {resultsExist && <section className="mt-8" aria-label="Aligned monograph comparison">
          {mode === 'remedies' ? <RemedyComparison rows={rows} remedies={selected} bookCode={bookCode} sectionKeys={sectionKeys} />
            : <BookComparison rows={rows} remedy={selected[0]} books={books.filter((item) => booksToShow.includes(item.code))} sectionKeys={sectionKeys} />}
        </section>}
        {!loading && !error && !resultsExist && selected.length > 0 && <div className="mt-6 rounded-2xl border border-archival bg-paper-100 p-5 text-sm leading-6 text-ink-muted">Select Compare to load the aligned sections. If a selected remedy is absent from a book, the comparison will label it as unavailable.</div>}
      </main>
      <footer className="mt-10 border-t border-archival bg-paper-100 py-5 text-center text-[11px] text-ink-subtle">Comparison preserves the source text and section labels for study.</footer>
    </div>
  )
}

function RemedyComparison({ rows, remedies, bookCode, sectionKeys }: {
  rows: MMCompareRow[]; remedies: RemedyIndexItem[]; bookCode: string; sectionKeys: string[]
}) {
  return <>
    <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
      <div><p className="font-mono text-[10px] uppercase tracking-widest text-sage">{bookCode}</p><h2 className="mt-1 font-serif text-2xl font-bold">Remedy sections aligned</h2></div>
      <span className="font-mono text-xs text-ink-subtle">{remedies.length} remedies · {sectionKeys.length} sections</span>
    </div>
    {remedies.map((remedy) => !rows.some((row) => row.remedy_id === remedy.remedy_id) && <div key={remedy.remedy_id} className="mb-3 rounded-xl border border-terracotta-border bg-terracotta-light p-3 text-sm">No {bookCode} monograph is loaded for {remedy.abbreviation}.</div>)}
    <div className="space-y-4">
      {sectionKeys.map((key) => {
        const sectionTitle = rows.find((row) => row.section_key === key)?.section_title ?? key
        return <article key={key} className="overflow-hidden rounded-2xl border border-archival bg-paper-50 shadow-paper">
          <h3 className="border-b border-archival bg-paper-100 px-4 py-3 font-serif text-lg font-bold">{sectionTitle}</h3>
          <div className="grid gap-px bg-archival md:grid-cols-3">
            {remedies.map((remedy) => {
              const row = rows.find((item) => item.remedy_id === remedy.remedy_id && item.section_key === key)
              return <div key={remedy.remedy_id} className="min-w-0 bg-paper-50 p-4">
                <p className="font-mono text-[10px] uppercase tracking-wide text-sage">{remedy.abbreviation}</p>
                <p className="mb-2 font-serif text-sm font-semibold">{remedy.full_name}</p>
                {row ? <div className="break-words text-sm leading-6 text-ink-muted" dangerouslySetInnerHTML={{ __html: row.body_html ?? '' }} />
                  : <p className="rounded-lg bg-paper-100 p-3 text-xs text-ink-subtle">Section not present in this monograph.</p>}
                {row && <Link to={`/materia-medica/${row.book_code}/${encodeURIComponent(row.monograph_title)}`} className="mt-3 inline-flex items-center gap-1 text-xs text-cobalt underline underline-offset-2">Open monograph <ChevronRight className="h-3 w-3" /></Link>}
              </div>
            })}
          </div>
        </article>
      })}
    </div>
  </>
}

function BookComparison({ rows, remedy, books, sectionKeys }: {
  rows: MMCompareRow[]; remedy: RemedyIndexItem; books: MMBook[]; sectionKeys: string[]
}) {
  return <>
    <div className="mb-4">
      <p className="font-mono text-[10px] uppercase tracking-widest text-sage">Same remedy · multiple books</p>
      <h2 className="mt-1 font-serif text-2xl font-bold">{remedy.full_name}</h2>
      <p className="mt-1 font-mono text-xs text-ink-subtle">{remedy.abbreviation}</p>
    </div>
    {books.map((book) => {
      const bookRows = rows.filter((row) => row.book_code === book.code)
      return <article key={book.code} className="mb-4 rounded-2xl border border-archival bg-paper-50 p-4 shadow-paper sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-archival pb-3">
          <div><p className="font-mono text-[10px] uppercase tracking-wide text-sage">{book.author} · {book.year ?? 'Date not listed'}</p><h3 className="mt-1 font-serif text-lg font-bold">{book.title}</h3></div>
          <span className="rounded-full bg-paper-200 px-2 py-1 font-mono text-[10px] text-ink-muted">{book.monograph_count ? 'Loaded' : 'In preparation'}</span>
        </div>
        {bookRows.length === 0 ? <p className="mt-3 rounded-lg bg-paper-100 p-3 text-sm text-ink-muted">No monograph for {remedy.abbreviation} is loaded in this book.</p> : (
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {sectionKeys.map((key) => {
              const row = bookRows.find((item) => item.section_key === key)
              return <section key={key} className="min-w-0 rounded-xl border border-archival bg-paper p-3">
                <h4 className="font-serif font-bold">{row?.section_title ?? key}</h4>
                {row ? <div className="mt-2 break-words text-sm leading-6 text-ink-muted" dangerouslySetInnerHTML={{ __html: row.body_html ?? '' }} />
                  : <p className="mt-2 rounded-lg bg-paper-100 p-2 text-xs text-ink-subtle">Section not present in this book.</p>}
              </section>
            })}
          </div>
        )}
      </article>
    })}
  </>
}
