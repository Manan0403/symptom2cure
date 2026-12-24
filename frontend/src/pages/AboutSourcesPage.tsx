import { Link } from 'react-router-dom'

type Source = {
  title: string
  author: string
  year: string
  category: string
  url: string
  attribution: string
}

const sources: Source[] = [
  {
    title: 'Repertory of the Homoeopathic Materia Medica',
    author: 'James Tyler Kent',
    year: '1897',
    category: 'Repertory · 3 grades',
    url: 'http://www.homeoint.org/books/kentrep/index.htm',
    attribution: 'Text public domain. HTML edition © 1998 Médi-T, via homeoint.org.',
  },
  {
    title: 'Repertory',
    author: 'Oscar E. Boericke',
    year: '1927',
    category: 'Repertory · 2 grades',
    url: 'http://www.homeoint.org/books4/boerirep/index.htm',
    attribution: 'Text public domain. HTML edition © 2000 Médi-T, via homeoint.org.',
  },
  {
    title: 'Pocket Manual of Homœopathic Materia Medica',
    author: 'William Boericke',
    year: '1927 · 9th edition',
    category: 'Materia Medica',
    url: 'http://www.homeoint.org/books/boericmm/index.htm',
    attribution: 'Text public domain. HTML edition © 1999 Médi-T, via homeoint.org.',
  },
  {
    title: 'Lectures on Homœopathic Materia Medica',
    author: 'James Tyler Kent',
    year: '1905',
    category: 'Materia Medica · lecture format',
    url: 'http://www.homeoint.org/books3/kentmm/index.htm',
    attribution: 'Text public domain. Online edition presented by Dr Robert Séror, via homeoint.org.',
  },
  {
    title: 'Keynotes and Characteristics with Comparisons',
    author: 'Henry Clay Allen',
    year: '1898',
    category: 'Materia Medica · keynotes',
    url: 'http://www.homeoint.org/books/allkeyn/index.htm',
    attribution: 'Text public domain. HTML edition © Médi-T, via homeoint.org.',
  },
]

export default function AboutSourcesPage() {
  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <header className="sticky top-0 z-30 border-b border-archival bg-paper/95 backdrop-blur-md">
        <div
          role="note"
          aria-label="Medical disclaimer"
          className="border-b border-terracotta/20 bg-terracotta-light/50 px-3 py-1.5 text-center text-[10px] sm:text-xs"
        >
          Study and reference tool only. It does not diagnose, prescribe, or replace professional medical care.
        </div>
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3 sm:px-6">
          <div>
            <p className="font-serif text-lg font-bold">Symptom2Cure</p>
            <p className="text-xs text-ink-subtle">About, sources, and methodology</p>
          </div>
          <Link to="/repertory" className="rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium hover:bg-paper-200">
            Return to repertory
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-10 px-4 py-8 sm:px-6 sm:py-12">
        <section className="max-w-3xl">
          <p className="font-mono text-xs uppercase tracking-widest text-sage">Project guide</p>
          <h1 className="mt-2 font-serif text-3xl font-bold tracking-tight sm:text-4xl">About Symptom2Cure</h1>
          <p className="mt-4 text-sm leading-6 text-ink-muted">
            Symptom2Cure is a homeopathic repertory and Materia Medica reference for study. It helps users
            explore source rubrics and compare the remedies listed in them. Its rankings summarize repertory
            data; they are not a diagnosis or a treatment recommendation.
          </p>
        </section>

        <section aria-labelledby="sources-heading">
          <div className="mb-4">
            <h2 id="sources-heading" className="font-serif text-2xl font-bold">Books and source credits</h2>
            <p className="mt-1 text-sm text-ink-muted">These editions are the project’s cited source set. Availability in the workspace expands as each parser, review, and database load is completed.</p>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {sources.map((source) => (
              <article key={source.title} className="rounded-2xl border border-archival bg-paper-50 p-5 shadow-paper">
                <p className="font-mono text-[10px] uppercase tracking-wider text-sage">{source.category}</p>
                <h3 className="mt-2 font-serif text-lg font-bold">{source.title}</h3>
                <p className="mt-1 text-sm text-ink-muted">{source.author} · {source.year}</p>
                <p className="mt-3 text-xs leading-5 text-ink-subtle">{source.attribution}</p>
                <a className="mt-3 inline-block text-xs font-medium text-cobalt underline underline-offset-2" href={source.url} target="_blank" rel="noreferrer">
                  View source edition
                </a>
              </article>
            ))}
          </div>
          <p className="mt-4 text-xs leading-5 text-ink-subtle">
            The books are public-domain texts. Their HTML digitizations remain credited to Médi-T or Dr Robert Séror as listed above.
          </p>
        </section>

        <section aria-labelledby="method-heading" className="rounded-2xl border border-archival bg-paper-100 p-5 sm:p-6">
          <h2 id="method-heading" className="font-serif text-2xl font-bold">How results are calculated</h2>
          <div className="mt-4 grid gap-6 md:grid-cols-2">
            <div>
              <h3 className="font-semibold">Current dashboard</h3>
              <p className="mt-2 text-sm leading-6 text-ink-muted">
                The current workspace uses its Kent repertory archive and ranks remedies by how many selected rubrics they cover and the source grades recorded for them.
              </p>
            </div>
            <div>
              <h3 className="font-semibold">Planned combined mode</h3>
              <p className="mt-2 text-sm leading-6 text-ink-muted">
                The planned expansion will combine Kent and Boericke evidence only through doctor-verified equivalent rubrics. Each grade is divided by that book’s maximum grade; for a remedy, the strongest normalized evidence is kept, with a 0.25 agreement bonus when both books support the equivalent rubric. Scores are added across selected rubrics, with their importance weights. Candidate mappings are excluded.
              </p>
            </div>
          </div>
          <p className="mt-4 border-t border-archival pt-4 text-xs leading-5 text-ink-subtle">
            Combined mode is not active yet. It will be presented as a study comparison with per-book evidence and score explanations after the review and validation steps are complete.
          </p>
        </section>

        <section className="border-t border-archival pt-5 text-xs leading-5 text-ink-subtle">
          <h2 className="font-serif text-lg font-bold text-ink">Use and limitations</h2>
          <p className="mt-2">
            This project is for educational reference. It does not diagnose illness, prescribe medicines, provide dosage instructions, or replace advice from a qualified health professional. For health concerns, consult an appropriate medical professional.
          </p>
        </section>
      </main>
    </div>
  )
}
