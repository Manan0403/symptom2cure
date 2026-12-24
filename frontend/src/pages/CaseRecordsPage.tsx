import { FormEvent, useState } from 'react'
import { ArrowLeft, BookOpen, ClipboardList, Plus, Save } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { useCaseWorkspace, type CaseHistoryEntry, type PatientCase } from '../features/cases/CaseWorkspaceContext'

function formatDate(value: string) {
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export default function CaseRecordsPage() {
  const navigate = useNavigate()
  const { activeCase, savedCases, updateActiveCase, saveActiveCase, createCase, openCase } = useCaseWorkspace()
  const [symptomNote, setSymptomNote] = useState('')
  const [visit, setVisit] = useState({ visitType: 'first' as 'first' | 'follow-up', visitDate: new Date().toLocaleDateString('en-CA'), chiefComplaint: '', duration: '', progression: '', currentMedications: '', allergies: '', followUpResponse: '', nextReviewDate: '' })
  const [message, setMessage] = useState('')

  const save = () => {
    setMessage(saveActiveCase() ? 'Case saved in this browser.' : 'Check that the case label and unique patient code are filled in.')
  }

  const addVisit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!visit.chiefComplaint.trim()) return
    const entry: CaseHistoryEntry = {
      id: globalThis.crypto?.randomUUID?.() ?? `visit-${Date.now()}`,
      createdAt: visit.visitDate ? new Date(`${visit.visitDate}T12:00:00`).toISOString() : new Date().toISOString(),
      kind: 'visit',
      ...visit,
    }
    updateActiveCase((current) => ({ history: [entry, ...current.history] }))
    setVisit({ visitType: 'follow-up', visitDate: new Date().toLocaleDateString('en-CA'), chiefComplaint: '', duration: '', progression: '', currentMedications: '', allergies: '', followUpResponse: '', nextReviewDate: '' })
    setMessage('Visit added to the case timeline.')
  }

  const addSymptomNote = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const note = symptomNote.trim()
    if (!note) return
    const entry: CaseHistoryEntry = {
      id: globalThis.crypto?.randomUUID?.() ?? `note-${Date.now()}`,
      createdAt: new Date().toISOString(),
      kind: 'symptoms',
      note,
    }
    updateActiveCase((current) => ({ history: [entry, ...current.history] }))
    setSymptomNote('')
    setMessage('Past symptom note added to this case.')
  }

  const startNewCase = () => {
    const hasWork = activeCase.caseLabel !== 'Working case' || activeCase.age.trim() || activeCase.preferredLanguage.trim() || activeCase.occupation.trim() || activeCase.history.length || activeCase.basket.length
    if (hasWork && !saveActiveCase()) {
      setMessage('Add a case label and patient code, then save this case before starting another.')
      return
    }
    createCase()
    setMessage('A new working case is ready. Save it to keep it in your case list.')
  }

  const openSaved = (row: PatientCase) => {
    const hasWork = activeCase.caseLabel !== 'Working case' || activeCase.age.trim() || activeCase.preferredLanguage.trim() || activeCase.occupation.trim() || activeCase.history.length || activeCase.basket.length
    if (activeCase.id !== row.id && hasWork && !saveActiveCase()) {
      setMessage('Add a case label and patient code, then save the current case before switching.')
      return
    }
    openCase(row.id)
    setMessage(`Opened ${row.caseLabel}.`)
  }

  const history = activeCase.history

  return (
    <div className="min-h-screen bg-paper font-sans text-ink">
      <header className="sticky top-0 z-30 border-b border-archival bg-paper/95 backdrop-blur-md">
        <div role="note" aria-label="Medical disclaimer" className="border-b border-terracotta/20 bg-terracotta-light/50 px-3 py-1.5 text-center text-[10px] sm:text-xs">
          Study and reference tool only. It does not diagnose, prescribe, or replace professional medical care.
        </div>
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-sage text-paper-50"><ClipboardList className="h-5 w-5" /></span>
            <div><p className="font-serif text-lg font-bold">Case Records</p><p className="text-xs text-ink-subtle">Local study workspace</p></div>
          </div>
          <Link to="/" className="rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-medium hover:bg-paper-200">Return to repertory</Link>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6 sm:py-9">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-archival pb-5">
          <div>
            <Link to="/" className="mb-3 inline-flex items-center gap-1.5 text-xs text-ink-muted hover:text-ink"><ArrowLeft className="h-3.5 w-3.5" /> Back to current case</Link>
            <h1 className="font-serif text-3xl font-bold tracking-tight">Patient case workspace</h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-muted">Keep an active symptom basket, save study cases, and record symptom notes and repertorization sessions.</p>
          </div>
          <button type="button" onClick={startNewCase} className="inline-flex items-center gap-2 rounded-lg bg-sage px-3.5 py-2.5 text-xs font-semibold text-paper-50 hover:bg-sage-hover"><Plus className="h-4 w-4" /> New case</button>
        </div>

        <div role="note" className="rounded-xl border border-terracotta/25 bg-terracotta-light/40 p-3 text-xs leading-5 text-ink-muted">
          Case details are saved only in this browser and are not uploaded to the project database. Use fictional or anonymized demo information; this version is not designed for real patient records.
        </div>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(18rem,0.85fr)]">
          <section className="rounded-2xl border border-archival bg-paper-50 p-5 shadow-paper">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div><p className="font-mono text-[10px] uppercase tracking-widest text-sage">Current working case</p><h2 className="mt-1 font-serif text-xl font-bold">{activeCase.caseLabel}</h2></div>
              <button type="button" onClick={save} className="inline-flex items-center gap-1.5 rounded-lg border border-sage px-3 py-2 text-xs font-semibold text-sage hover:bg-sage-light"><Save className="h-3.5 w-3.5" /> Save case</button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-medium text-ink-muted">Case label
                <input value={activeCase.caseLabel} onChange={(event) => updateActiveCase({ caseLabel: event.target.value })} maxLength={80} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-sage" placeholder="Example: Demo case A" />
              </label>
              <label className="text-xs font-medium text-ink-muted">Clinic patient code
                <input value={activeCase.patientCode} onChange={(event) => updateActiveCase({ patientCode: event.target.value.toUpperCase() })} maxLength={40} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-sage" placeholder="Example: P-0001" />
                <span className="mt-1 block text-[10px] font-normal text-ink-subtle">Auto-numbered for this browser; edit it to use your clinic’s existing OPD or patient number.</span>
              </label>
              <label className="text-xs font-medium text-ink-muted">Age or age range (optional)
                <input value={activeCase.age} onChange={(event) => updateActiveCase({ age: event.target.value })} maxLength={20} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-sage" placeholder="Example: 30s" />
              </label>
              <label className="text-xs font-medium text-ink-muted">Preferred language (optional)
                <input value={activeCase.preferredLanguage} onChange={(event) => updateActiveCase({ preferredLanguage: event.target.value })} maxLength={40} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-sage" placeholder="Example: Hindi, Marathi" />
              </label>
              <label className="text-xs font-medium text-ink-muted">Occupation (optional)
                <input value={activeCase.occupation} onChange={(event) => updateActiveCase({ occupation: event.target.value })} maxLength={80} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink outline-none focus:border-sage" placeholder="Optional context" />
              </label>
            </div>

            <form onSubmit={addVisit} className="mt-5 border-t border-archival pt-4">
              <h3 className="font-serif text-base font-bold">Record a clinic visit</h3>
              <p className="mt-1 text-[11px] leading-5 text-ink-subtle">Each visit is saved separately in the timeline, so follow-ups don’t overwrite earlier notes.</p>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <label className="text-xs font-medium text-ink-muted">Visit type
                  <select value={visit.visitType} onChange={(event) => setVisit({ ...visit, visitType: event.target.value as 'first' | 'follow-up' })} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink"><option value="first">First visit</option><option value="follow-up">Follow-up</option></select>
                </label>
                <label className="text-xs font-medium text-ink-muted">Visit date
                  <input type="date" value={visit.visitDate} onChange={(event) => setVisit({ ...visit, visitDate: event.target.value })} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" />
                </label>
                <label className="text-xs font-medium text-ink-muted sm:col-span-2">Main complaint
                  <textarea value={visit.chiefComplaint} onChange={(event) => setVisit({ ...visit, chiefComplaint: event.target.value })} rows={2} maxLength={1200} required className="mt-1.5 w-full resize-y rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" placeholder="What brought the patient to the clinic?" />
                </label>
                <label className="text-xs font-medium text-ink-muted">Duration
                  <input value={visit.duration} onChange={(event) => setVisit({ ...visit, duration: event.target.value })} maxLength={120} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" placeholder="Example: 3 weeks" />
                </label>
                <label className="text-xs font-medium text-ink-muted">Progression / change
                  <input value={visit.progression} onChange={(event) => setVisit({ ...visit, progression: event.target.value })} maxLength={240} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" placeholder="Since onset or last visit" />
                </label>
                <label className="text-xs font-medium text-ink-muted">Current medicines
                  <textarea value={visit.currentMedications} onChange={(event) => setVisit({ ...visit, currentMedications: event.target.value })} rows={2} maxLength={600} className="mt-1.5 w-full resize-y rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" placeholder="Optional; include other treatments" />
                </label>
                <label className="text-xs font-medium text-ink-muted">Allergies or sensitivities
                  <textarea value={visit.allergies} onChange={(event) => setVisit({ ...visit, allergies: event.target.value })} rows={2} maxLength={600} className="mt-1.5 w-full resize-y rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" placeholder="Optional" />
                </label>
                {visit.visitType === 'follow-up' && <>
                  <label className="text-xs font-medium text-ink-muted">Response since last visit
                    <textarea value={visit.followUpResponse} onChange={(event) => setVisit({ ...visit, followUpResponse: event.target.value })} rows={2} maxLength={800} className="mt-1.5 w-full resize-y rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" placeholder="Improved, unchanged, worsened, or new observations" />
                  </label>
                  <label className="text-xs font-medium text-ink-muted">Next review date
                    <input type="date" value={visit.nextReviewDate} onChange={(event) => setVisit({ ...visit, nextReviewDate: event.target.value })} className="mt-1.5 w-full rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm text-ink" />
                  </label>
                </>}
              </div>
              <div className="mt-3 flex justify-end"><button type="submit" disabled={!visit.chiefComplaint.trim()} className="rounded-lg bg-sage px-3.5 py-2.5 text-xs font-semibold text-paper-50 hover:bg-sage-hover disabled:opacity-40">Add visit to timeline</button></div>
            </form>

            <form onSubmit={addSymptomNote} className="mt-5 border-t border-archival pt-4">
              <label className="text-xs font-semibold text-ink">Add a past symptom note
                <textarea value={symptomNote} onChange={(event) => setSymptomNote(event.target.value)} rows={3} maxLength={1200} className="mt-1.5 w-full resize-y rounded-lg border border-archival bg-paper px-3 py-2.5 text-sm leading-5 text-ink outline-none focus:border-sage" placeholder="Record a dated symptom observation for this study case…" />
              </label>
              <div className="mt-2 flex items-center justify-between gap-3">
                <span className="text-[11px] text-ink-subtle">Notes are time-stamped when added.</span>
                <button type="submit" disabled={!symptomNote.trim()} className="rounded-lg border border-archival bg-paper-100 px-3 py-2 text-xs font-semibold text-ink hover:bg-paper-200 disabled:opacity-40">Add note</button>
              </div>
            </form>
            {message && <p role="status" className="mt-3 text-xs text-sage">{message}</p>}
          </section>

          <section className="rounded-2xl border border-archival bg-paper-50 p-5 shadow-paper">
            <div className="flex items-center justify-between gap-3"><h2 className="font-serif text-xl font-bold">Saved cases</h2><span className="rounded-full border border-archival bg-paper-100 px-2 py-1 font-mono text-[10px] text-ink-muted">{savedCases.length}</span></div>
            {savedCases.length ? <ul className="mt-4 space-y-2">{savedCases.map((row) => (
              <li key={row.id} className={`rounded-xl border p-3 ${row.id === activeCase.id ? 'border-sage bg-sage-light/40' : 'border-archival bg-paper-100'}`}>
                <div className="flex items-start justify-between gap-3"><div className="min-w-0"><p className="truncate font-serif text-sm font-semibold">{row.caseLabel}</p><p className="mt-0.5 font-mono text-[10px] text-ink-subtle">{row.patientCode}{row.age ? ` · ${row.age}` : ''}</p><p className="mt-1 text-[11px] text-ink-muted">{row.history.length} history entries · {row.basket.length} current rubrics</p></div>
                  <button type="button" onClick={() => openSaved(row)} className="shrink-0 rounded-lg border border-archival bg-paper-50 px-2.5 py-1.5 text-[11px] font-semibold hover:border-sage">{row.id === activeCase.id ? 'Current' : 'Open'}</button>
                </div>
                <p className="mt-2 text-[10px] text-ink-subtle">Updated {formatDate(row.updatedAt)}</p>
              </li>
            ))}</ul> : <div className="mt-4 rounded-xl border-2 border-dashed border-archival p-5 text-center"><BookOpen className="mx-auto h-6 w-6 text-ink-subtle" /><p className="mt-2 font-serif text-sm font-semibold">No saved cases yet</p><p className="mt-1 text-xs leading-5 text-ink-subtle">Add a case label and patient code, then choose Save case.</p></div>}
          </section>
        </div>

        <section className="rounded-2xl border border-archival bg-paper-50 p-5 shadow-paper">
          <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="font-mono text-[10px] uppercase tracking-widest text-sage">Past symptoms & work</p><h2 className="mt-1 font-serif text-xl font-bold">{activeCase.caseLabel} timeline</h2></div><Link to="/" className="text-xs font-medium text-cobalt underline underline-offset-2">Continue repertorization</Link></div>
          {history.length ? <ol className="mt-4 space-y-3">{history.map((entry) => (
            <li key={entry.id} className="rounded-xl border border-archival bg-paper-100 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2"><span className="font-mono text-[10px] uppercase tracking-wider text-sage">{entry.kind === 'analysis' ? `${entry.repertoryCode === 'KENT' ? 'Kent' : 'Boericke'} repertorization` : entry.kind === 'visit' ? `${entry.visitType === 'follow-up' ? 'Follow-up' : 'First'} clinic visit` : 'Symptom note'}</span><time className="text-[10px] text-ink-subtle">{formatDate(entry.createdAt)}</time></div>
                {entry.kind === 'visit' && <div className="mt-2 space-y-1.5 text-xs leading-5 text-ink-muted">
                  {entry.chiefComplaint && <p><strong className="text-ink">Main complaint:</strong> {entry.chiefComplaint}</p>}
                  {entry.duration && <p><strong className="text-ink">Duration:</strong> {entry.duration}</p>}
                  {entry.progression && <p><strong className="text-ink">Progression:</strong> {entry.progression}</p>}
                  {entry.currentMedications && <p><strong className="text-ink">Current medicines:</strong> {entry.currentMedications}</p>}
                  {entry.allergies && <p><strong className="text-ink">Allergies / sensitivities:</strong> {entry.allergies}</p>}
                  {entry.followUpResponse && <p><strong className="text-ink">Response since last visit:</strong> {entry.followUpResponse}</p>}
                  {entry.nextReviewDate && <p><strong className="text-ink">Next review:</strong> {new Date(`${entry.nextReviewDate}T12:00:00`).toLocaleDateString()}</p>}
                </div>}
              {entry.note && <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-ink">{entry.note}</p>}
              {entry.rubrics?.length ? <div className="mt-2 space-y-1">{entry.rubrics.map((rubric) => <p key={`${entry.id}-${rubric.rubric_id}`} className="text-xs text-ink-muted">• {rubric.path}</p>)}</div> : null}
              {entry.topRemedies?.length ? <p className="mt-3 border-t border-archival pt-2 text-xs text-ink-muted">Top coverage: {entry.topRemedies.join(', ')}</p> : null}
            </li>
          ))}</ol> : <p className="mt-4 rounded-xl bg-paper-100 p-4 text-sm text-ink-subtle">No past symptoms or repertorization sessions have been recorded for this case yet.</p>}
        </section>
      </main>
    </div>
  )
}
