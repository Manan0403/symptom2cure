import { newCase, type CaseHistoryEntry, type PatientCase } from '../cases/CaseWorkspaceContext'
import { addDays } from './dates'
import { highestToken, type ClinicState } from './types'

export const DEMO_CLINIC_NAME = 'Neem Tree Homeopathy Clinic (demo)'

interface DemoPatient {
  name: string
  age: string
  complaint: string
  duration: string
  allergies: string
  medicines: string
  /** Days from today; negative is in the past. */
  lastVisit: number
  nextReview: number | null
  /** Place in today's list, when they have come in today. */
  token?: number
}

// Every person here is invented.
const PATIENTS: DemoPatient[] = [
  { name: 'Asha', age: '34', complaint: 'Headache on one side, worse in bright light', duration: '3 weeks', allergies: 'None known', medicines: 'None', lastVisit: -14, nextReview: 0, token: 1 },
  { name: 'Vikram', age: '52', complaint: 'Knee pain and stiffness on first moving', duration: '6 months', allergies: 'Penicillin', medicines: 'Blood pressure tablet', lastVisit: -21, nextReview: 0, token: 2 },
  { name: 'Meera', age: '8', complaint: 'Dry cough at night', duration: '5 days', allergies: 'None known', medicines: 'None', lastVisit: -7, nextReview: 0, token: 3 },
  { name: 'Farhan', age: '27', complaint: 'Acidity and burning after meals', duration: '2 months', allergies: 'None known', medicines: 'Antacid when needed', lastVisit: -10, nextReview: 0, token: 4 },
  { name: 'Leela', age: '41', complaint: 'Itchy, dry skin on both hands', duration: '4 months', allergies: 'Dust', medicines: 'Moisturising cream', lastVisit: -28, nextReview: -7 },
  { name: 'Joseph', age: '63', complaint: 'Shortness of breath on damp days', duration: '2 years', allergies: 'Aspirin', medicines: 'Inhaler', lastVisit: -24, nextReview: -3 },
  { name: 'Nisha', age: '19', complaint: 'Runny nose and sneezing in the morning', duration: '1 month', allergies: 'Pollen', medicines: 'None', lastVisit: -15, nextReview: -1 },
  { name: 'Ramesh', age: '46', complaint: 'Constipation while travelling', duration: '3 weeks', allergies: 'None known', medicines: 'None', lastVisit: -5, nextReview: 2 },
  { name: 'Tara', age: '30', complaint: 'Earache after a cold', duration: '4 days', allergies: 'None known', medicines: 'None', lastVisit: -2, nextReview: 5 },
  { name: 'Harish', age: '58', complaint: 'Dizziness on standing up', duration: '2 weeks', allergies: 'Sulfa medicines', medicines: 'Diabetes tablet', lastVisit: -30, nextReview: null },
]

const caseIdAt = (index: number) => `demo-patient-${String(index + 1).padStart(2, '0')}`

export function demoCases(today: string): PatientCase[] {
  return PATIENTS.map((patient, index) => {
    const id = caseIdAt(index)
    const visitDate = addDays(today, patient.lastVisit)
    const createdAt = `${visitDate}T06:30:00.000Z`
    const visit: CaseHistoryEntry = {
      id: `${id}-visit-1`, createdAt, kind: 'visit', visitType: 'first', visitDate,
      chiefComplaint: patient.complaint, duration: patient.duration, progression: '',
      currentMedications: patient.medicines, allergies: patient.allergies, followUpResponse: '',
      nextReviewDate: patient.nextReview === null ? '' : addDays(today, patient.nextReview),
    }
    return { ...newCase(`DEMO-${String(index + 1).padStart(2, '0')}`), id, caseLabel: `${patient.name} (demo)`, age: patient.age, createdAt, updatedAt: createdAt, history: [visit] }
  })
}

const isDemoRecord = (row: { caseId: string }) => PATIENTS.some((_, index) => caseIdAt(index) === row.caseId)

/** Replaces the demo patients' records and leaves records of any other case alone. */
export function withDemoRecords(state: ClinicState, today: string): ClinicState {
  const demo = PATIENTS.flatMap((patient, index) => patient.token
    ? [{ id: `${caseIdAt(index)}-today`, caseId: caseIdAt(index), date: today, token: patient.token, reason: patient.complaint, status: 'waiting' as const }]
    : [])
  const others = state.appointments.filter((row) => !isDemoRecord(row))
  // A reset starts the demo numbers again, after any patient who is not part of the demo.
  const lastOtherToken = highestToken({ appointments: others }, today)
  const appointments = [...others, ...demo.map((row) => ({ ...row, token: lastOtherToken + row.token }))]
  return {
    ...state,
    demoLoaded: true,
    appointments,
    lastToken: { date: today, token: highestToken({ appointments }, today) },
    prescriptions: state.prescriptions.filter((row) => !isDemoRecord(row)),
    bills: state.bills.filter((row) => !isDemoRecord(row)),
  }
}
