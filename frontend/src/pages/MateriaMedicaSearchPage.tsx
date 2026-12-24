import { FormEvent, Fragment, useEffect, useMemo, useState } from 'react'
import { ArrowLeft, BookOpen, ChevronLeft, ChevronRight, LoaderCircle, Search } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, type MMSearchHit } from '../lib/api/client'

const sectionOptions = [
  ['general', 'General'], ['mind', 'Mind'], ['head', 'Head'], ['eyes', 'Eyes'], ['ears', 'Ears'],
  ['nose', 'Nose'], ['face', 'Face'], ['mouth', 'Mouth'], ['throat', 'Throat'], ['stomach', 'Stomach'],
  ['abdomen', 'Abdomen'], ['rectum', 'Rectum'], ['urinary', 'Urinary'], ['male', 'Male'], ['female', 'Female'],
  ['respiratory', 'Respiratory'], ['chest', 'Chest'], ['heart', 'Heart'], ['back', 'Back'],
  ['extremities', 'Extremities'], ['sleep', 'Sleep'], ['fever', 'Fever'], ['skin', 'Skin'],
  ['modalities', 'Modalities'], ['relationship', 'Relationship'], ['dose', 'Dose'], ['other', 'Other'],
]

export default function MateriaMedicaSearchPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const query = searchParams.get('q') ?? ''
  const page = Math.max(1, Number(searchParams.get('page') ?? 1) || 1)
  const [draft, setDraft] = useState(query)
  const [book, setBook] = useState(searchParams.get('book') ?? '')
  const [section, setSection] = useState(searchParams.get('section') ?? '')
  const [books, setBooks] = useState<{ code: string; title: string; monograph_count: number }[]>([])
  const [results, setResults] = useState<MMSearchHit[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.mmBooks().then((items) => setBooks(items)).catch(() => setError('The book list could not be loaded.'))
  }, [])

  useEffect(() => {
    setDraft(query)
    if (!query.trim()) {
      setResults([])
      return
    }
    let active = true
    setLoading(true)
    setError('')
    api.searchMM(query, { books: book ? [book] : undefined, sections: section ? [section] : undefined, page })
      .then((items) => { if (active) setResults(items) })
      .catch(() => { if (active) setError('The search could not be completed. Check the database connection and try again.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [query, page, book, section])

  const groups = useMemo(() => {
    const grouped = new Map<string, MMSearchHit[]>()
    results.forEach((hit) => {
      const key = hit.remedy_id == null ? `unlinked:${hit.book_code}:${hit.monograph_title}` : `remedy:${hit.remedy_id}`
      grouped.set(key, [...(grouped.get(key) ?? []), hit])
    })
    return [...grouped.values()]
  }, [results])

  function submit(event: FormEvent) {
    event.preventDefault()
    const next = new URLSearchParams()
    if (draft.trim()) next.set('q', draft.trim())
    if (book) next.set('book', book)
    if (section) next.set('section', section)
    setSearchParams(next)
  }

  function changeFilter(which: 'book' | 'section', value: string) {
    if (which === 'book') setBook(value)
    else setSection(value)
    const next = new URLSearchParams(searchParams)
    if (value) next.set(which, value)
    else next.delete(which)
    next.delete('page')
    setSearchParams(next)
  }

  function goToPage(nextPage: number) {
    const next = new URLSearchParams(searchParams)
    next.set('page', String(nextPage))
    setSearchParams(next)
  }

  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <header className="sticky top-0 z-30 border-b border-archival bg-paper/95 backdrop-blur-md">
        <div role="note" aria-label="Medical disclaimer" className="border-b border-terracotta/20 bg-terracotta-light/50 px-3 py-1.5 text-center text-[10px] sm:text-xs">
          Study and reference tool only. It does not diagnose, prescribe, or replace professional medical care.
        </div>
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link to="/materia-medica" className="flex min-w-0 items-center gap-3">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sage text-paper-50"><BookOpen className="h-5 w-5" /></span>
            <span className="truncate font-serif text-lg font-bold sm:text-xl">Materia Medica Search</span>
          </Link>
          <div className="flex shrink-0 items-center gap-2">
            <Link to="/cases" className="rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium hover:bg-paper-200">Case records</Link>
            <Link to="/repertory" className="rounded-lg border border-sage bg-sage px-3 py-2 text-xs font-medium text-paper-50 hover:bg-sage-hover">Return to active case</Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-6 sm:px-6 sm:py-10">
        <Link to="/materia-medica" className="inline-flex items-center gap-2 text-sm text-ink-muted hover:text-ink"><ArrowLeft className="h-4 w-4" /> Library</Link>
        <section className="mt-5">
          <p className="font-mono text-xs uppercase tracking-widest text-sage">Search source text</p>
          <h1 className="mt-2 font-serif text-3xl font-bold tracking-tight sm:text-4xl">Find a passage</h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-ink-muted">Use words to find passages, quotation marks for a phrase, or a minus sign to exclude a word. Search results are references to the books, not medical advice.</p>
        </section>

        <form onSubmit={submit} className="mt-6 rounded-2xl border border-archival bg-paper-50 p-3 shadow-paper sm:p-4">
          <label htmlFor="mm-query" className="sr-only">Search the Materia Medica</label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <input id="mm-query" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder={'Try: "burning stomach" -thirst'}
              className="min-w-0 flex-1 rounded-lg border border-archival bg-paper px-3 py-3 text-sm outline-none placeholder:text-ink-faint focus:border-sage focus:ring-2 focus:ring-sage/20" />
            <button type="submit" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-sage px-5 py-2.5 text-sm font-semibold text-paper-50 hover:bg-sage-hover focus:outline-none focus:ring-2 focus:ring-sage focus:ring-offset-2">
              <Search className="h-4 w-4" /> Search
            </button>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <label className="text-xs font-medium text-ink-muted">Book
              <select value={book} onChange={(event) => changeFilter('book', event.target.value)} className="mt-1 block min-h-10 w-full rounded-lg border border-archival bg-paper px-3 text-sm text-ink focus:border-sage focus:outline-none focus:ring-2 focus:ring-sage/20">
                <option value="">All books</option>
                {books.map((item) => <option key={item.code} value={item.code}>{item.title}{item.monograph_count === 0 ? ' (in preparation)' : ''}</option>)}
              </select>
            </label>
            <label className="text-xs font-medium text-ink-muted">Section
              <select value={section} onChange={(event) => changeFilter('section', event.target.value)} className="mt-1 block min-h-10 w-full rounded-lg border border-archival bg-paper px-3 text-sm text-ink focus:border-sage focus:outline-none focus:ring-2 focus:ring-sage/20">
                <option value="">All sections</option>
                {sectionOptions.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
          </div>
        </form>

        {loading && <div role="status" className="mt-5 flex items-center gap-2 rounded-xl border border-archival bg-paper-100 p-4 text-sm text-ink-muted"><LoaderCircle className="h-4 w-4 animate-spin" />Searching the loaded books…</div>}
        {error && <div role="alert" className="mt-5 rounded-xl border border-terracotta-border bg-terracotta-light p-4 text-sm">{error}</div>}
        {!loading && query.trim() && !error && results.length === 0 && (
          <div className="mt-5 rounded-2xl border border-archival bg-paper-100 p-6 sm:p-8">
            <h2 className="font-serif text-xl font-bold">No passages found</h2>
            <p className="mt-2 text-sm leading-6 text-ink-muted">Try fewer words, remove a filter, or check the spelling. Only books that are loaded are searched.</p>
          </div>
        )}
        {!query.trim() && <div className="mt-5 rounded-2xl border border-archival bg-paper-100 p-6 text-sm leading-6 text-ink-muted">Enter a word or phrase to search. For example, use <span className="font-mono">"burning stomach"</span> for an exact phrase or <span className="font-mono">burning -thirst</span> to exclude a term.</div>}

        {!loading && results.length > 0 && <section className="mt-6" aria-label="Search results">
          <div className="mb-3 flex items-center justify-between gap-3">
            <p className="font-mono text-xs text-ink-subtle">Page {page} · {results.length} passages</p>
            <div className="flex gap-2">
              <button type="button" onClick={() => goToPage(page - 1)} disabled={page <= 1} className="inline-flex min-h-9 items-center gap-1 rounded-lg border border-archival bg-paper-50 px-3 text-xs disabled:opacity-40"><ChevronLeft className="h-4 w-4" /> Previous</button>
              <button type="button" onClick={() => goToPage(page + 1)} disabled={results.length < 20} className="inline-flex min-h-9 items-center gap-1 rounded-lg border border-archival bg-paper-50 px-3 text-xs disabled:opacity-40">Next <ChevronRight className="h-4 w-4" /></button>
            </div>
          </div>
          <div className="space-y-3">
            {groups.map((group) => {
              const first = group[0]
              return <article key={first.remedy_id ?? `${first.book_code}:${first.monograph_title}`} className="rounded-2xl border border-archival bg-paper-50 p-4 shadow-paper sm:p-5">
                <div className="flex flex-wrap items-start justify-between gap-2 border-b border-archival pb-3">
                  <div>
                    <h2 className="font-serif text-lg font-bold">{first.remedy_name || first.monograph_title}</h2>
                    {first.abbreviation && <p className="mt-0.5 font-mono text-xs text-ink-subtle">{first.abbreviation}</p>}
                  </div>
                  <Link to={`/materia-medica/${first.book_code}/${encodeURIComponent(first.monograph_title)}`} className="text-xs font-medium text-cobalt underline underline-offset-2">Open monograph</Link>
                </div>
                <ul className="mt-2 divide-y divide-archival">
                  {group.map((hit, index) => <li key={`${hit.monograph_id}:${hit.section_key}:${index}`} className="py-3 first:pt-2 last:pb-0">
                    <p className="font-mono text-[10px] uppercase tracking-wide text-sage">{hit.section_title} · {hit.book_title}</p>
                    <p className="mt-1 text-sm leading-6 text-ink-muted"><SafeHighlight text={hit.headline} /></p>
                  </li>)}
                </ul>
              </article>
            })}
          </div>
        </section>}
      </main>
      <footer className="mt-10 border-t border-archival bg-paper-100 py-5 text-center text-[11px] leading-5 text-ink-subtle">Search results quote source passages for study. See each book for its edition and digitization credits.</footer>
    </div>
  )
}

function SafeHighlight({ text }: { text: string }) {
  const chunks = text.split(/(<b>|<\/b>)/gi)
  let highlighted = false
  return <>{chunks.map((chunk, index) => {
    if (chunk.toLowerCase() === '<b>') { highlighted = true; return null }
    if (chunk.toLowerCase() === '</b>') { highlighted = false; return null }
    return highlighted ? <strong key={index} className="rounded bg-terracotta-light px-0.5 font-semibold text-ink">{chunk}</strong> : <Fragment key={index}>{chunk}</Fragment>
  })}</>
}
