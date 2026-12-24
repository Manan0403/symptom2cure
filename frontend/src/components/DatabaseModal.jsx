import React from 'react'
import { X, Database, CheckCircle2, AlertCircle } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'

export default function DatabaseModal({ isOpen, onClose, status }) {
  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/30 backdrop-blur-xs">
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0.95 }}
          className="w-full max-w-lg bg-paper-50 border border-archival rounded-2xl shadow-2xl overflow-hidden"
        >
          <div className="p-5 border-b border-archival bg-paper-100 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Database className="w-5 h-5 text-sage" />
              <div>
                <h3 className="font-serif text-base font-bold text-ink">PostgreSQL Data Source</h3>
                <p className="text-xs text-ink-subtle">The database is the application source of truth.</p>
              </div>
            </div>
            <button onClick={onClose} className="p-1 text-ink-subtle hover:text-ink rounded" aria-label="Close database status">
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="p-6 space-y-4 text-xs font-sans">
            <div className={`p-3 rounded-xl border flex items-center gap-2 ${status?.connected ? 'bg-sage-light text-sage border-sage/40' : 'bg-rose-50 text-rose-700 border-rose-200'}`}>
              {status?.connected ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
              <span>{status?.connected ? `Connected to ${status.title}` : 'PostgreSQL is unavailable. Configure the backend database connection.'}</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
              {[
                ['Rubrics', status?.total_rubrics],
                ['Remedy records', status?.total_remedies],
                ['In rubrics', status?.linked_remedies],
                ['Mappings', status?.total_mappings],
              ].map(([label, value]) => (
                <div key={label} className="p-2.5 rounded-xl bg-paper-100 border border-archival">
                  <div className="text-[10px] font-mono uppercase text-ink-subtle">{label}</div>
                  <div className="font-mono text-sm font-bold text-ink mt-0.5">{value ?? '—'}</div>
                </div>
              ))}
            </div>

            <div className="rounded-xl bg-paper-100 border border-archival p-3 space-y-1.5">
              <div><span className="font-semibold text-ink">Repertory:</span> {status?.code || 'KENT'}</div>
              <div><span className="font-semibold text-ink">Grade scale:</span> 1 to {status?.grade_max ?? 3}, higher is stronger</div>
              <div><span className="font-semibold text-ink">Attribution:</span> {status?.attribution || 'Source credit is listed on About & Sources.'}</div>
            </div>

            <p className="text-[11px] leading-relaxed text-ink-subtle">
              The offline MakerFest setup uses a local PostgreSQL database loaded from the same reviewed pipeline data.
              This remains a study and reference tool, not a diagnostic or prescribing system.
            </p>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  )
}
