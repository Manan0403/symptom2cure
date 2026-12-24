/**
 * Records for the clinic screens. The patient is always a `PatientCase` from the case workspace and
 * is referred to by `caseId`: name, code, visits, allergies and next-review dates live there.
 * Dates are `YYYY-MM-DD` in Indian time. Money is a whole number of paise.
 */
export type AppointmentStatus = 'waiting' | 'in-consultation' | 'done'

export interface Appointment {
  id: string
  caseId: string
  date: string
  token: number
  reason: string
  status: AppointmentStatus
}

export interface PrescriptionItem {
  /** Remedy from the loaded list, always chosen by the doctor and never filled in from a ranking. */
  remedyId: number
  remedyName: string
  potency: string
  dose: string
  duration: string
}

/** Never edited once saved: a correction is a new version that shares the `seriesId`. */
export interface Prescription {
  id: string
  seriesId: string
  version: number
  caseId: string
  date: string
  items: PrescriptionItem[]
  advice: string
  createdAt: string
}

export interface Payment {
  id: string
  date: string
  method: 'cash' | 'upi'
  amountPaise: number
}

/** Never deleted: a cancelled bill keeps its receipt number and stays visible. */
export interface Bill {
  id: string
  receiptNo: number
  caseId: string
  date: string
  consultationPaise: number
  medicinePaise: number
  payments: Payment[]
  cancelledAt: string | null
}

export interface ClinicState {
  version: 1
  demoLoaded: boolean
  appointments: Appointment[]
  prescriptions: Prescription[]
  bills: Bill[]
  /** Last receipt number given out. It only ever goes up, even after a demo reset. */
  lastReceiptNo: number
  /** Last token given out and its day, so taking a patient off the list does not free their number. Missing in older data. */
  lastToken?: { date: string; token: number }
}

/** Highest token given out on a day, including to patients since taken off the list. */
export function highestToken({ appointments, lastToken }: Pick<ClinicState, 'appointments' | 'lastToken'>, date: string) {
  return Math.max(0, lastToken?.date === date ? lastToken.token : 0, ...appointments.filter((row) => row.date === date).map((row) => row.token))
}
