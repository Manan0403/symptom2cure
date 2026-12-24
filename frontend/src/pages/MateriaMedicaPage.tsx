import { useEffect, useMemo, useState } from 'react'
import { ArrowLeft, BookOpen, ChevronRight, LoaderCircle, Search, Columns3, Link as LinkIcon } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, type MMBook, type MMIndexEntry, type MMMonograph, type RemedyIndexItem, type RemedyRubric } from '../lib/api/client'

const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
const loadedBook = 'BOERICKE_MM'

function normalizeAbbreviation(value: string) {
  return value.trim().toLocaleLowerCase().replace(/\.$/, '')
}

export default function MateriaMedicaPage() {
  const navigate = useNavigate()
  const { abbreviation, bookCode, title } = useParams()
  const [books, setBooks] = useState<MMBook[]>([])
  const [entries, setEntries] = useState<MMIndexEntry[]>([])
  const [selectedLetter, setSelectedLetter] = useState('A')
  const [monograph, setMonograph] = useState<MMMonograph | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [linkedRubrics, setLinkedRubrics] = useState<RemedyRubric[]>([])
  const isReader = Boolean(abbreviation || (bookCode && title))

  useEffect(() => {
    let active = true
    api.mmBooks()
      .then((data) => { if (active) setBooks(data) })
      .catch(() => { if (active) setError('The library could not be loaded. Check the database connection and try again.') })
      .finally(() => { if (active && !isReader) setLoading(false) })
    return () => { active = false }
  }, [isReader])

  useEffect(() => {
    if (isReader) return
    let active = true
    setLoading(true)
    setError('')
    api.mmBookIndex(loadedBook, selectedLetter)
      .then((data) => { if (active) setEntries(data) })
      .catch(() => { if (active) setError('The Boericke index could not be loaded. Please try again.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [isReader, selectedLetter])

  useEffect(() => {
    if (!isReader) return
    let active = true
    setLoading(true)
    setError('')
    setMonograph(null)
    setLinkedRubrics([])
    const load = async () => {
      try {
        if (bookCode && title) {
          const result = await api.mmMonographByTitle(bookCode, title)
          if (active) setMonograph(result)
          if (active && result.remedy_id) setLinkedRubrics(await api.remedyRubrics(result.remedy_id))
          return
        }
        const matches: RemedyIndexItem[] = await api.searchRemedies(abbreviation ?? '')
        const remedy = matches.find((item) => normalizeAbbreviation(item.abbreviation) === normalizeAbbreviation(abbreviation ?? ''))
        if (!remedy) {
          if (active) setError(`No canonical remedy record was found for “${abbreviation}”.`)
          return
        }
        const results = await api.mmMonographs(remedy.remedy_id, loadedBook)
        const result = results.find((item) => item.book_code === loadedBook)
        if (active && result) setMonograph(result)
        else if (active) setError(`No Boericke monograph is loaded for ${remedy.abbreviation}.`)
        if (active) setLinkedRubrics(await api.remedyRubrics(remedy.remedy_id))
      } catch {
        if (active) setError('This reference could not be loaded. Check the database connection and try again.')
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => { active = false }
  }, [isReader, abbreviation, bookCode, title])

  const tableOfContents = useMemo(() => monograph?.sections ?? [], [monograph])
  const selectedBook = books.find((book) => book.code === loadedBook)

  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <header className="sticky top-0 z-30 border-b border-archival bg-paper/95 backdrop-blur-md">
        <div role="note" aria-label="Medical disclaimer" className="border-b border-terracotta/20 bg-terracotta-light/50 px-3 py-1.5 text-center text-[10px] sm:text-xs">
          Study and reference tool only. It does not diagnose, prescribe, or replace professional medical care.
        </div>
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link to="/materia-medica" className="flex min-w-0 items-center gap-3 rounded-lg focus:outline-none focus:ring-2 focus:ring-sage">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-sage text-paper-50"><BookOpen className="h-5 w-5" /></span>
            <span className="min-w-0">
              <span className="block truncate font-serif text-lg font-bold sm:text-xl">Materia Medica Library</span>
              <span className="hidden text-xs text-ink-subtle sm:block">Classical texts for study and reference</span>
            </span>
          </Link>
          <div className="flex shrink-0 items-center gap-2">
            <Link to="/cases" className="rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium hover:bg-paper-200">Case records</Link>
            <Link to="/repertory" className="rounded-lg border border-sage bg-sage px-3 py-2 text-xs font-medium text-paper-50 hover:bg-sage-hover">Return to active case</Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-10">
        {isReader ? (
          <>
            <Link to="/materia-medica" className="mb-5 inline-flex items-center gap-2 text-sm text-ink-muted hover:text-ink">
              <ArrowLeft className="h-4 w-4" /> Back to the library
            </Link>
            {loading ? <LoadingState label="Loading monograph…" /> : error ? <ErrorState message={error} /> : monograph ? (
              <article className="mx-auto max-w-5xl">
                <div className="border-b border-archival pb-5">
                  <p className="font-mono text-[11px] uppercase tracking-widest text-sage">{monograph.book_title} · {monograph.book_code}</p>
                  <h1 className="mt-2 font-serif text-3xl font-bold tracking-tight sm:text-4xl">{monograph.title}</h1>
                  {monograph.common_name && <p className="mt-1 text-base text-ink-muted">{monograph.common_name}</p>}
                  {monograph.abbreviation && <p className="mt-3 font-mono text-xs text-ink-subtle">Remedy abbreviation: {monograph.abbreviation}</p>}
                  <p className="mt-3 text-xs leading-5 text-ink-subtle">{monograph.attribution}</p>
                  {monograph.abbreviation && <div className="mt-4 flex flex-wrap gap-2">
                    <button type="button" onClick={() => navigate('/repertory', { state: { remedyId: monograph.remedy_id } })} className="inline-flex items-center gap-2 rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium hover:bg-paper-200"><LinkIcon className="h-3.5 w-3.5" /> In the repertory</button>
                  </div>}
                </div>

                <div className="mt-6 grid gap-8 lg:grid-cols-[15rem_minmax(0,1fr)]">
                  <nav aria-label="Monograph sections" className="h-fit rounded-2xl border border-archival bg-paper-100 p-4 lg:sticky lg:top-28">
                    <h2 className="font-serif text-lg font-bold">Contents</h2>
                    <ul className="mt-3 grid grid-cols-2 gap-1 sm:grid-cols-3 lg:grid-cols-1">
                      {tableOfContents.map((section) => (
                        <li key={`${section.ordinal}-${section.section_key}`}>
                          <a href={`#section-${section.ordinal}`} className="block rounded-md px-2 py-1.5 text-xs text-ink-muted hover:bg-paper-200 hover:text-ink focus:outline-none focus:ring-2 focus:ring-sage">
                            {section.section_title}
                          </a>
                        </li>
                      ))}
                    </ul>
                  </nav>
                  <div className="min-w-0 space-y-8">
                    {tableOfContents.map((section) => (
                      <section id={`section-${section.ordinal}`} key={`${section.ordinal}-${section.section_key}`} className="scroll-mt-28 border-b border-archival pb-7 last:border-0">
                        <h2 className="mb-3 font-serif text-2xl font-bold">{section.section_title}</h2>
                        <div className="prose prose-zinc max-w-none break-words text-sm leading-7 [&_em]:text-sage [&_p]:my-3" dangerouslySetInnerHTML={{ __html: section.body_html }} />
                      </section>
                    ))}
                    {monograph.source_url && <a href={monograph.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-cobalt underline underline-offset-2">View digitized source <ChevronRight className="h-3 w-3" /></a>}
                  </div>
                </div>
                <section className="mt-8 rounded-2xl border border-archival bg-paper-100 p-4" aria-label="In the repertory">
                  <h2 className="font-serif text-xl font-bold">In the Kent repertory</h2>
                  <p className="mt-1 text-xs text-ink-muted">These entries connect this remedy to the symptom index. Add a specific rubric to the current case.</p>
                  {linkedRubrics.length ? <ul className="mt-3 grid gap-2 sm:grid-cols-2">{linkedRubrics.map((rubric) => <li key={rubric.rubric_id} className="rounded-xl border border-archival bg-paper-50 p-3">
                    <p className="text-sm leading-5">{rubric.path}</p><p className="mt-1 font-mono text-[10px] text-ink-subtle">Grade {rubric.grade}</p>
                    <button type="button" onClick={() => navigate('/repertory', { state: { addRubricId: rubric.rubric_id } })} className="mt-2 rounded-lg bg-sage px-3 py-2 text-xs font-medium text-paper-50 hover:bg-sage-hover">Add to case</button>
                  </li>)}</ul> : <p className="mt-3 text-sm text-ink-subtle">No linked Kent rubrics found for this remedy.</p>}
                </section>
              </article>
            ) : null}
          </>
        ) : (
          <>
            <section className="mb-8 max-w-3xl">
              <p className="font-mono text-xs uppercase tracking-widest text-sage">Browse the source collection</p>
              <h1 className="mt-2 font-serif text-3xl font-bold tracking-tight sm:text-4xl">Materia Medica</h1>
              <p className="mt-3 text-sm leading-6 text-ink-muted">Read the source texts by remedy and section. Entries are presented as reference material; the app does not turn them into diagnosis or treatment advice.</p>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link to="/materia-medica/search" className="inline-flex items-center gap-2 rounded-lg bg-sage px-4 py-2.5 text-sm font-medium text-paper-50 hover:bg-sage-hover focus:outline-none focus:ring-2 focus:ring-sage focus:ring-offset-2">
                  <Search className="h-4 w-4" /> Search the books
                </Link>
                <Link to="/materia-medica/compare" className="inline-flex items-center gap-2 rounded-lg border border-archival bg-paper-100 px-4 py-2.5 text-sm font-medium text-ink hover:bg-paper-200 focus:outline-none focus:ring-2 focus:ring-sage focus:ring-offset-2">
                  <Columns3 className="h-4 w-4 text-sage" /> Compare monographs
                </Link>
              </div>
            </section>

            {error && <ErrorState message={error} />}
            {loading && books.length === 0 ? <LoadingState label="Loading the library…" /> : (
              <>
                <section aria-label="Materia Medica books" className="grid gap-3 md:grid-cols-3">
                  {books.map((book) => {
                    const available = book.code === loadedBook && book.monograph_count > 0
                    return (
                      <article key={book.code} className={`rounded-2xl border p-4 sm:p-5 ${available ? 'border-sage-border bg-paper-50 shadow-paper' : 'border-archival bg-paper-100'}`}>
                        <div className="flex items-start justify-between gap-3">
                          <BookOpen className={`mt-0.5 h-5 w-5 shrink-0 ${available ? 'text-sage' : 'text-ink-subtle'}`} />
                          <span className={`rounded-full px-2 py-1 font-mono text-[10px] ${available ? 'bg-sage-light text-sage' : 'bg-paper-200 text-ink-subtle'}`}>{available ? 'Available' : 'In preparation'}</span>
                        </div>
                        <h2 className="mt-3 font-serif text-lg font-bold leading-snug">{book.title}</h2>
                        <p className="mt-1 text-xs text-ink-muted">{book.author}{book.year ? ` · ${book.year}` : ''}{book.edition ? ` · ${book.edition} edition` : ''}</p>
                        <p className="mt-3 text-xs text-ink-subtle">{book.monograph_count.toLocaleString()} monographs</p>
                        <p className="mt-3 border-t border-archival pt-3 text-[11px] leading-5 text-ink-subtle">{book.attribution}</p>
                      </article>
                    )
                  })}
                </section>

                {selectedBook && <section className="mt-10" aria-labelledby="remedy-index-heading">
                  <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
                    <div>
                      <p className="font-mono text-[10px] uppercase tracking-widest text-sage">{selectedBook.author} · {selectedBook.year}</p>
                      <h2 id="remedy-index-heading" className="mt-1 font-serif text-2xl font-bold">{selectedBook.title}</h2>
                    </div>
                    <span className="font-mono text-xs text-ink-subtle">{selectedBook.monograph_count.toLocaleString()} entries</span>
                  </div>
                  <div className="mt-5 grid grid-cols-6 gap-1.5 sm:grid-cols-9 lg:grid-cols-[repeat(13,minmax(0,1fr))]">
                    {letters.map((letter) => (
                      <button key={letter} type="button" onClick={() => setSelectedLetter(letter)} aria-pressed={letter === selectedLetter}
                        className={`min-h-9 rounded-lg border text-xs font-mono transition-colors focus:outline-none focus:ring-2 focus:ring-sage ${letter === selectedLetter ? 'border-sage bg-sage text-paper-50' : 'border-archival bg-paper-50 text-ink-muted hover:bg-paper-200'}`}>
                        {letter}
                      </button>
                    ))}
                  </div>
                  <div className="mt-4 min-h-48">
                    {loading ? <LoadingState label={`Loading entries under ${selectedLetter}…`} /> : error ? null : entries.length === 0 ? (
                      <div className="rounded-2xl border border-archival bg-paper-100 p-6 text-sm text-ink-muted">No monographs begin with {selectedLetter}.</div>
                    ) : (
                      <ul className="grid min-w-0 grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                        {entries.map((entry) => (
                          <li key={entry.monograph_id} className="min-w-0">
                            <Link to={`/materia-medica/${loadedBook}/${encodeURIComponent(entry.title)}`} className="flex h-full min-w-0 items-center justify-between gap-3 rounded-xl border border-archival bg-paper-50 p-3 shadow-subtle hover:border-sage-border hover:bg-sage-light focus:outline-none focus:ring-2 focus:ring-sage">
                              <span className="min-w-0">
                                <span className="block truncate font-serif text-sm font-semibold">{entry.title}</span>
                                {entry.common_name && <span className="mt-0.5 block truncate text-xs text-ink-subtle">{entry.common_name}</span>}
                              </span>
                              <ChevronRight className="h-4 w-4 shrink-0 text-ink-subtle" />
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </section>}
              </>
            )}
          </>
        )}
      </main>
      <footer className="mt-10 border-t border-archival bg-paper-100 py-5 text-center text-[11px] leading-5 text-ink-subtle">
        <p>Materia Medica is shown for study and reference. Edition and digitization credits are listed for each book.</p>
        <Link to="/about" className="mt-1 inline-block text-cobalt underline underline-offset-2">About and source credits</Link>
      </footer>
    </div>
  )
}

function LoadingState({ label }: { label: string }) {
  return <div role="status" className="flex items-center gap-2 rounded-xl border border-archival bg-paper-100 p-4 text-sm text-ink-muted"><LoaderCircle className="h-4 w-4 animate-spin" />{label}</div>
}

function ErrorState({ message }: { message: string }) {
  return <div role="alert" className="rounded-xl border border-terracotta-border bg-terracotta-light p-4 text-sm text-ink">{message}</div>
}
