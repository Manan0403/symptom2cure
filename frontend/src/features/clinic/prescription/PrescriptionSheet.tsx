import type { PatientCase } from '../../cases/CaseWorkspaceContext'
import type { Prescription } from '../types'
import { formatDay, PrintSheet } from './clinicParts'

interface PrescriptionSheetProps {
  row: Prescription
  patient: PatientCase
  /** The newest version of the same prescription; it is `row` itself when nothing replaced it. */
  newest: Prescription
}

export default function PrescriptionSheet({ row, patient, newest }: PrescriptionSheetProps) {
  return (
    <PrintSheet label="Prescription to print" title="Prescription" patient={patient} demoNote="Demo, not a valid prescription"
      reference={<><p>Date {formatDay(row.date)}</p>{newest.version > 1 && <p className="text-ink-muted">Version {row.version}</p>}</>}>
      {newest.id !== row.id && (
        <p className="mt-4 border-2 border-terracotta p-2 font-semibold text-terracotta">Replaced, do not use. Version {newest.version} of {formatDay(newest.date)} replaces this one.</p>
      )}
      <ol className="mt-4 divide-y divide-ink-border border-y border-archival">
        {row.items.map((item, index) => (
          <li key={index} className="py-2 [overflow-wrap:anywhere]">
            <p className="font-semibold">{index + 1}. {item.remedyName}, {item.potency}</p>
            <p>Dose: {item.dose}</p>
            <p>Duration: {item.duration}</p>
          </li>
        ))}
      </ol>
      {row.advice && <div className="mt-3 [overflow-wrap:anywhere]"><p className="font-semibold">Advice</p><p className="whitespace-pre-wrap">{row.advice}</p></div>}
      <div className="mt-14 flex justify-end print:mt-12"><p className="w-56 border-t border-ink pt-1 text-center">Doctor's signature</p></div>
    </PrintSheet>
  )
}
