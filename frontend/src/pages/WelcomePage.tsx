import { GraduationCap, Stethoscope } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { Disclaimer } from '../components/PageHeader'
import { PATHWAYS, usePathway, type Pathway } from '../features/pathway/PathwayContext'

const CHOICES = [
  { pathway: 'practice' as Pathway, Icon: Stethoscope, who: 'For homeopathy practitioners, whether new or senior', what: "See today's patients, open a case and check why each remedy ranks.", className: 'bg-sage text-paper-50 hover:bg-sage-hover', soft: 'text-paper-200' },
  { pathway: 'learning' as Pathway, Icon: GraduationCap, who: 'For students and interns', what: 'Work through cases yourself and see how each choice changes the ranking.', className: 'border border-sage-border bg-sage-light text-ink hover:bg-paper-200', soft: 'text-ink-muted' },
]

export default function WelcomePage() {
  const navigate = useNavigate()
  const { pathway, choosePathway } = usePathway()
  const start = (next: Pathway) => {
    choosePathway(next)
    navigate(PATHWAYS[next].home)
  }

  return (
    <div className="flex min-h-screen flex-col bg-paper font-sans text-ink">
      <Disclaimer />
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-4 py-10 sm:px-6">
        <h1 className="font-serif text-4xl font-semibold tracking-tight sm:text-5xl">Symptom2Cure</h1>
        <p className="mt-3 max-w-xl text-base leading-7 text-ink-muted">Kent, Boericke and the Materia Medica in one place. How will you use it?</p>
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          {CHOICES.map(({ pathway: option, Icon, who, what, className, soft }) => (
            <button key={option} type="button" onClick={() => start(option)}
              className={`flex min-h-[15rem] flex-col rounded-2xl p-6 text-left transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-4 sm:p-8 ${className}`}>
              <Icon className="h-7 w-7" aria-hidden="true" />
              <span className="mt-auto pt-8 font-serif text-3xl font-semibold">{PATHWAYS[option].label}</span>
              <span className="mt-2 text-sm font-medium">{who}</span>
              <span className={`mt-1 text-sm leading-6 ${soft}`}>{what}</span>
              {pathway === option && <span className="mt-3 text-xs font-semibold">You used this last time</span>}
            </button>
          ))}
        </div>
        <p className="mt-6 text-xs text-ink-subtle">You can switch at any time. The two sides keep separate cases. <Link to="/about" className="underline underline-offset-2">About and sources</Link></p>
      </main>
    </div>
  )
}
