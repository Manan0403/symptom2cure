import billing from './billing/section'
import followUps from './followups/section'
import prescription from './prescription/section'
import queue from './queue/section'

/** Clinic screens in menu order. Patient screens open at `/clinic/<path>/<caseId>`. */
export const clinicSections = { queue, prescription, billing, followUps }
