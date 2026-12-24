import React, { useEffect, useState } from 'react'
import { X, BookOpen } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { Link } from 'react-router-dom'
import { api } from '../lib/api/client'

export default function MateriaMedicaDrawer({ remedyId, onClose, onAddRubric, repertoryCode = 'KENT' }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [rubrics, setRubrics] = useState([])
  const [rubricsError, setRubricsError] = useState('')

  useEffect(() => {
    if (!remedyId) return
    let active = true
    setLoading(true)
    setError('')
    api.remedy(remedyId, repertoryCode)
      .then((remedy) => { if (active) setData(remedy) })
      .catch(() => { if (active) setError('Could not load this remedy from the database.') })
      .finally(() => { if (active) setLoading(false) })
    api.remedyRubrics(remedyId, repertoryCode)
      .then((items) => { if (active) setRubrics(items) })
      .catch(() => { if (active) setRubricsError('Repertory entries could not be loaded.') })
    return () => { active = false }
  }, [remedyId, repertoryCode])

  useEffect(() => {
    const handleKeyDown = (event) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  if (!remedyId) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 overflow-hidden bg-ink/30 backdrop-blur-xs flex justify-end">
        <button className="flex-1 cursor-default" onClick={onClose} aria-label="Close remedy details" />
        <motion.aside
          initial={{ x: '100%' }}
          animate={{ x: 0 }}
          exit={{ x: '100%' }}
          transition={{ type: 'spring', damping: 30, stiffness: 300 }}
          className="w-full max-w-xl bg-paper-50 border-l border-archival shadow-2xl h-full flex flex-col relative z-10"
          aria-label="Remedy reference"
        >
          <div className="p-6 border-b border-archival bg-paper-100 flex items-start justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 mb-1 text-sage">
                <BookOpen className="w-4 h-4" />
                <span className="font-mono text-xs uppercase tracking-widest font-bold">Remedy reference</span>
              </div>
              <h2 className="font-serif text-2xl font-bold text-ink">{data?.full_name || (loading ? 'Loading remedy…' : 'Remedy')}</h2>
              {data?.abbreviation && <div className="font-mono text-sm font-bold text-terracotta mt-1">{data.abbreviation}</div>}
            </div>
            <button onClick={onClose} className="p-1.5 rounded-lg border border-archival text-ink-subtle hover:text-ink hover:bg-paper-200" aria-label="Close">
              <X className="w-5 h-5" />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-6 space-y-4 text-sm text-ink-muted">
            {loading && <p className="text-xs font-mono">Loading database record…</p>}
            {error && <p role="alert" className="text-terracotta">{error}</p>}
            {data && (
              <>
                {data.common_name && <p><span className="font-semibold text-ink">Common name:</span> {data.common_name}</p>}
                {data.kingdom && <p><span className="font-semibold text-ink">Kingdom:</span> {data.kingdom}</p>}
                <section className="rounded-xl border border-archival bg-paper-100 p-4 text-xs leading-relaxed">
                  <h3 className="font-serif font-bold text-ink">Boericke summary</h3>
                  {data.materia_summary
                    ? <p className="mt-2">{data.materia_summary}</p>
                    : <p className="mt-2">{data.has_materia_medica
                      ? 'A source monograph is available in the Materia Medica library, but no summary section is available.'
                      : 'A Materia Medica monograph has not been loaded for this remedy yet.'}</p>}
                </section>
                {data.has_materia_medica && <Link to={`/mm/${encodeURIComponent(data.abbreviation)}`} className="inline-flex rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium text-cobalt underline">Open full monograph</Link>}
                <section className="rounded-xl border border-archival p-4">
                  <h3 className="font-serif font-bold text-ink">In the repertory</h3>
                  {rubricsError && <p className="mt-2 text-xs text-terracotta">{rubricsError}</p>}
                  <ul className="mt-2 space-y-2">{rubrics.map((rubric) => <li key={rubric.rubric_id} className="rounded-lg bg-paper-100 p-2.5 text-xs">
                    <p className="leading-5 text-ink">{rubric.path}</p><p className="mt-1 text-ink-subtle">{rubric.repertory_code} · grade {rubric.grade}</p>
                    <button type="button" onClick={() => onAddRubric?.(rubric.rubric_id)} className="mt-2 rounded border border-sage px-2 py-1 font-medium text-sage">Add rubric to case</button>
                  </li>)}</ul>
                  {!loading && rubrics.length === 0 && !rubricsError && <p className="mt-2 text-xs text-ink-subtle">No {repertoryCode === 'KENT' ? 'Kent' : 'Boericke'} rubric entries found.</p>}
                </section>
                <p className="text-[11px] leading-relaxed text-ink-subtle">
                  Remedy names are reference data. This repertorization is for study and does not diagnose or prescribe.
                </p>
              </>
            )}
          </div>
        </motion.aside>
      </div>
    </AnimatePresence>
  )
}
