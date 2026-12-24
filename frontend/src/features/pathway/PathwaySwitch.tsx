import { ArrowLeftRight, GraduationCap, Stethoscope } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PATHWAYS, usePathway } from './PathwayContext'

const linkClass = 'flex items-center gap-1.5 px-2.5 py-1.5 text-xs text-ink-muted transition-colors hover:bg-paper-200 hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-sage'

/** Header control: go to this side's home page, or switch sides. */
export default function PathwaySwitch() {
  const { pathway } = usePathway()
  if (!pathway) {
    return <Link to="/" className={`${linkClass} rounded-lg border border-archival bg-paper-100`}>Choose a pathway</Link>
  }
  const { homeLabel, home } = PATHWAYS[pathway]
  const Icon = pathway === 'practice' ? Stethoscope : GraduationCap
  return (
    <div className="flex shrink-0 overflow-hidden rounded-lg border border-archival bg-paper-100">
      <Link to={home} aria-label={homeLabel} className={linkClass}>
        <Icon className="h-3.5 w-3.5 text-sage" /><span className="hidden sm:inline">{homeLabel}</span>
      </Link>
      <Link to="/" aria-label="Switch pathway" title="Switch between practising and learning" className={`${linkClass} border-l border-archival`}>
        <ArrowLeftRight className="h-3.5 w-3.5" />
      </Link>
    </div>
  )
}
