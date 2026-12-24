import { GraduationCap } from 'lucide-react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'

/** Learning home. P8.1 and P8.2 add the guided case and the practice cases. */
export default function LearnPage() {
  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <PageHeader title="Learn" subtitle="Practice for students and interns" icon={<GraduationCap className="h-5 w-5" />} />
      <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
        <h1 className="font-serif text-3xl font-bold tracking-tight">Learn by working through a case</h1>
        <p className="mt-4 text-base leading-7 text-ink-muted">Choose symptoms in the repertory, compare the remedies, and check which grades made up each score. Cases you make here are kept apart from clinic cases.</p>
        <Link to="/repertory" className="mt-6 inline-block rounded-lg bg-sage px-4 py-2.5 text-sm font-semibold text-paper-50 hover:bg-sage-hover">Open the repertory</Link>
        <p className="mt-10 border-t border-archival pt-4 text-sm text-ink-muted">Practice cases with feedback are being prepared.</p>
      </main>
    </div>
  )
}
