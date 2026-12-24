import { useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { PatientCase } from '../../cases/CaseWorkspaceContext'
import { useClinic } from '../ClinicContext'
import { dayInIndia } from '../dates'
import type { Prescription } from '../types'
import { emptyBox, formatDay, PatientPicker, primaryButton, newId, RecordHeading, secondaryButton, textLink, UnknownPatient, usePatients } from './clinicParts'
import { correctionOf, emptyDraft, hasContent, keepDraft, newestVersion, readDraft, type Draft } from './draft'
import PrescriptionForm from './PrescriptionForm'
import PrescriptionSheet from './PrescriptionSheet'

const newestFirst = (a: Prescription, b: Prescription) => b.createdAt.localeCompare(a.createdAt)
const addressOf = (row: Prescription) => `/clinic/prescription/${encodeURIComponent(row.caseId)}?view=${encodeURIComponent(row.id)}`
const remedyNames = (row: Prescription) => row.items.map((item) => `${item.remedyName}, ${item.potency}`).join('; ')

/** The latest visit that has something written in this field. */
function latestRecorded(patient: PatientCase, field: 'allergies' | 'currentMedications') {
  const dayOf = (entry: PatientCase['history'][number]) => entry.visitDate || dayInIndia(new Date(entry.createdAt))
  return (patient.history ?? [])
    .filter((entry) => entry.kind === 'visit' && entry[field]?.trim())
    .map((entry) => ({ text: entry[field]!.trim(), day: dayOf(entry) }))
    .sort((a, b) => b.day.localeCompare(a.day))[0]
}

function PatientSafety({ patient }: { patient: PatientCase }) {
  const rows = [
    { label: 'Allergies', found: latestRecorded(patient, 'allergies') },
    { label: 'Current medicines', found: latestRecorded(patient, 'currentMedications') },
  ]
  return (
    <aside aria-label="Allergies and current medicines" className="sticky bottom-0 z-20 -mx-4 max-h-40 overflow-y-auto border-t-2 border-terracotta bg-terracotta-light px-4 py-3 text-sm sm:mx-0 lg:bottom-auto lg:top-32 lg:max-h-[60vh] lg:w-72 lg:shrink-0 lg:self-start">
      <dl className="grid grid-cols-2 gap-4 lg:grid-cols-1">
        {rows.map(({ label, found }) => (
          <div key={label} className="min-w-0 break-words">
            <dt className="text-xs text-ink-muted">{label}</dt>
            <dd className="whitespace-pre-wrap font-semibold">{found?.text ?? 'Not recorded'}</dd>
            {found && <dd className="text-xs text-ink-muted">Visit on {formatDay(found.day)}</dd>}
          </div>
        ))}
      </dl>
    </aside>
  )
}

function PatientPrescriptions({ patient }: { patient: PatientCase }) {
  const { prescriptions, problem, updateClinic } = useClinic()
  const navigate = useNavigate()
  const location = useLocation()
  const [search] = useSearchParams()
  const [draft, setDraft] = useState(() => readDraft(patient.id))
  const [draftKept, setDraftKept] = useState(true)
  const [refusal, setRefusal] = useState('')
  const viewId = search.get('view')
  const home = `/clinic/prescription/${encodeURIComponent(patient.id)}`
  const own = prescriptions.filter((row) => row.caseId === patient.id).sort(newestFirst)
  const viewed = own.find((row) => row.id === viewId)
  const corrects = own.find((row) => row.id === draft.correctsId)

  // A correction whose original is gone, for example after Reset demo, has nothing left to correct.
  if (draft.correctsId && !corrects) setDraft(emptyDraft())

  const changeDraft = (next: Draft) => {
    setDraft(next)
    setRefusal('')
    setDraftKept(keepDraft(patient.id, next))
  }

  const save = () => {
    // Another tab can save the same draft, or correct the same prescription, while this one is open.
    const alreadySaved = own.find((row) => row.id === draft.id)
    if (alreadySaved) {
      changeDraft({ ...draft, id: newId(), correctsId: alreadySaved.id })
      return setRefusal('Not saved. This prescription was already saved in another tab. What you typed here is kept below as a correction: check it, then save again.')
    }
    const newest = corrects && newestVersion(own, corrects)
    if (newest && newest.id !== corrects.id) {
      return setRefusal(`Not saved. Version ${newest.version} was saved in another tab after you started. Discard this draft, then correct version ${newest.version} instead.`)
    }
    updateClinic((current) => {
      if (current.prescriptions.some((row) => row.id === draft.id)) return current
      const earlier = current.prescriptions.find((row) => row.id === draft.correctsId)
      const saved: Prescription = {
        id: draft.id,
        seriesId: earlier?.seriesId ?? draft.id,
        version: earlier ? newestVersion(current.prescriptions, earlier).version + 1 : 1,
        caseId: patient.id,
        date: dayInIndia(),
        items: draft.items.flatMap((item) => item.remedyId === null ? [] : [{
          remedyId: item.remedyId, remedyName: item.remedyName, potency: item.potency.trim(), dose: item.dose.trim(), duration: item.duration.trim(),
        }]),
        advice: draft.advice.trim(),
        createdAt: new Date().toISOString(),
      }
      return { ...current, prescriptions: [...current.prescriptions, saved] }
    })
    changeDraft(emptyDraft())
    navigate(`${home}?view=${encodeURIComponent(draft.id)}`, { state: { saved: true } })
  }

  if (viewId) {
    if (!viewed) return <p role="alert" className="mt-5 text-sm">This prescription was not found for this patient. <Link to={home} className={textLink}>See this patient's prescriptions</Link></p>
    const newest = newestVersion(own, viewed)
    const replaced = newest.id !== viewed.id
    const drafting = hasContent(draft)
    return (
      <section className="mt-5">
        <div className="print:hidden">
          <RecordHeading>Version {viewed.version}{replaced && ', replaced'}</RecordHeading>
          {location.state?.saved && !problem && <p role="status" className="mt-1 text-sm text-sage">Prescription saved.</p>}
          {replaced && <p className="mt-1 text-sm">A newer version replaces this one. <Link to={addressOf(newest)} className={textLink}>Open version {newest.version}</Link></p>}
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <button type="button" onClick={() => window.print()} className={primaryButton}>Print</button>
            {!replaced && <button type="button" disabled={drafting} onClick={() => { changeDraft(correctionOf(viewed)); navigate(home) }} className={secondaryButton}>Correct</button>}
            <Link to={home} className={textLink}>{drafting ? 'Back to the unfinished prescription' : 'New prescription and earlier ones'}</Link>
          </div>
          {!replaced && drafting && <p className="mt-2 text-xs text-ink-muted">This patient has an unfinished prescription. Save or discard it before correcting this one.</p>}
        </div>
        <PrescriptionSheet row={viewed} patient={patient} newest={newest} />
      </section>
    )
  }

  return <>
    {refusal && <p role="alert" className="mt-5 rounded-xl border border-terracotta-border bg-terracotta-light p-3 text-sm">{refusal}</p>}
    <div className="mt-5 flex flex-col gap-6 lg:flex-row lg:gap-10">
      <PrescriptionForm key={draft.id} draft={draft} corrects={corrects} draftKept={draftKept} onChange={changeDraft} onSave={save} onDiscard={() => changeDraft(emptyDraft())} />
      <PatientSafety patient={patient} />
    </div>
    <section aria-labelledby="earlier-heading" className="mt-10">
      <h2 id="earlier-heading" className="font-serif text-xl font-bold">Saved prescriptions</h2>
      <PrescriptionList rows={own} all={own} empty="Nothing has been prescribed for this patient yet." />
    </section>
  </>
}

function PrescriptionList({ rows, all, empty, nameOf }: { rows: Prescription[]; all: Prescription[]; empty: string; nameOf?: (row: Prescription) => string | undefined }) {
  if (!rows.length) return <p className={`mt-4 ${emptyBox}`}>{empty}</p>
  return (
    <ul className="mt-4 divide-y divide-ink-border border-y border-archival">
      {rows.map((row) => {
        const newest = newestVersion(all, row)
        const patientName = nameOf?.(row)
        const missing = nameOf && !patientName
        return (
          <li key={row.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 py-3">
            <div className="min-w-0 flex-1 basis-48 break-words">
              {nameOf && <p className="font-serif text-lg font-semibold">{patientName ?? 'Case not found'}</p>}
              <p className="text-sm">{remedyNames(row)}</p>
              <p className="text-xs text-ink-muted">{formatDay(row.date)}, version {row.version}{newest.id !== row.id && <span className="font-semibold text-terracotta">, replaced by version {newest.version}</span>}</p>
            </div>
            {!missing && <Link to={addressOf(row)} aria-label={`View version ${row.version} of ${formatDay(row.date)}${patientName ? ` for ${patientName}` : ''}`} className={textLink}>View</Link>}
          </li>
        )
      })}
    </ul>
  )
}

export default function PrescriptionPage() {
  const { caseId } = useParams()
  const { prescriptions } = useClinic()
  const patientById = usePatients()
  const patient = caseId ? patientById(caseId) : undefined

  if (patient) return <>
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 print:hidden">
      <div className="min-w-0 break-words">
        <h1 className="font-serif text-3xl font-bold tracking-tight">Prescription for {patient.caseLabel}</h1>
        <p className="mt-1 text-sm text-ink-muted">{patient.patientCode}{patient.age && `, age ${patient.age}`}</p>
      </div>
      <Link to="/clinic/prescription" className={textLink}>Change patient</Link>
    </div>
    <PatientPrescriptions key={patient.id} patient={patient} />
  </>

  const recent = prescriptions.filter((row) => newestVersion(prescriptions, row).id === row.id).sort(newestFirst).slice(0, 8)
  return <>
    <h1 className="font-serif text-3xl font-bold tracking-tight">Prescription</h1>
    {caseId && <UnknownPatient />}
    <div className="mt-6 grid gap-10 lg:grid-cols-2">
      <PatientPicker path="prescription" />
      <section aria-labelledby="recent-heading" className="min-w-0">
        <h2 id="recent-heading" className="font-serif text-xl font-bold">Recent prescriptions</h2>
        <PrescriptionList rows={recent} all={prescriptions} nameOf={(row) => patientById(row.caseId)?.caseLabel} empty="No prescriptions yet. Choose a patient to write one." />
      </section>
    </div>
  </>
}
