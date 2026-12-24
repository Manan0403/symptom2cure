import { NavLink } from 'react-router-dom'
import { clinicSections } from './sections'

export default function ClinicNav() {
  const ready = Object.values(clinicSections).filter((section) => section.ready)
  if (ready.length < 2) return null
  return (
    <nav aria-label="Clinic" className="mb-6 flex gap-5 overflow-x-auto border-b border-archival print:hidden">
      {ready.map(({ path, label }) => (
        <NavLink key={label} to={`/clinic${path && `/${path}`}`} end={!path}
          className={({ isActive }) => `shrink-0 border-b-2 pb-2 text-sm font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-sage ${isActive ? 'border-sage text-ink' : 'border-transparent text-ink-muted hover:text-ink'}`}>
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
