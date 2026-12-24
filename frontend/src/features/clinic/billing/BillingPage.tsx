import { useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { PatientCase } from '../../cases/CaseWorkspaceContext'
import { useClinic } from '../ClinicContext'
import { dayInIndia } from '../dates'
import type { Bill, Payment } from '../types'
import { Confirm, emptyBox, formatDay, PatientPicker, primaryButton, RecordHeading, secondaryButton, textLink, UnknownPatient, usePatients } from '../prescription/clinicParts'
import { BillForm, PaymentForm, type NewBill } from './BillForms'
import { billAmounts, formatRupees, totalDue } from './money'
import ReceiptSheet from './ReceiptSheet'

const newestFirst = (a: Bill, b: Bill) => b.receiptNo - a.receiptNo
const homeOf = (caseId: string) => `/clinic/billing/${encodeURIComponent(caseId)}`
const addressOf = (bill: Bill) => `${homeOf(bill.caseId)}?bill=${encodeURIComponent(bill.id)}`

function BillList({ bills, empty, nameOf }: { bills: Bill[]; empty: string; nameOf?: (bill: Bill) => string | undefined }) {
  if (!bills.length) return <p className={`mt-4 ${emptyBox}`}>{empty}</p>
  return (
    <ul className="mt-4 divide-y divide-ink-border border-y border-archival">
      {bills.map((bill) => {
        const { total, due } = billAmounts(bill)
        const patientName = nameOf?.(bill)
        const missing = nameOf && !patientName
        return (
          <li key={bill.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-3">
            <div className="min-w-0 flex-1 basis-40 break-words">
              {nameOf && <p className="font-serif text-lg font-semibold">{patientName ?? 'Case not found'}</p>}
              <p className="text-sm">Receipt {bill.receiptNo}, {formatDay(bill.date)}</p>
            </div>
            <div className="text-right text-sm tabular-nums">
              <p className={bill.cancelledAt ? 'text-ink-muted line-through' : 'font-semibold'}>{formatRupees(total)}</p>
              <p className={bill.cancelledAt || due ? 'text-terracotta' : 'text-sage'}>{bill.cancelledAt ? 'Cancelled' : due ? `${formatRupees(due)} due` : 'Paid'}</p>
            </div>
            {!missing && <Link to={addressOf(bill)} aria-label={`View receipt ${bill.receiptNo}`} className={textLink}>View</Link>}
          </li>
        )
      })}
    </ul>
  )
}

function OpenBill({ bill, patient }: { bill: Bill; patient: PatientCase }) {
  const { problem, updateClinic } = useClinic()
  const location = useLocation()
  const [cancelling, setCancelling] = useState(false)
  const [kept, setKept] = useState(false)
  const { paid, due } = billAmounts(bill)

  const changeBill = (change: (current: Bill) => Bill) =>
    updateClinic((current) => ({ ...current, bills: current.bills.map((row) => row.id === bill.id ? change(row) : row) }))

  const recordPayment = (payment: Omit<Payment, 'date'>) => changeBill((current) => {
    const payments = current.payments ?? []
    const refused = payment.amountPaise > billAmounts(current).due || payments.some((row) => row.id === payment.id)
    return refused ? current : { ...current, payments: [...payments, { ...payment, date: dayInIndia() }] }
  })

  const cancel = () => {
    changeBill((current) => current.cancelledAt ? current : { ...current, cancelledAt: new Date().toISOString() })
    setCancelling(false)
  }

  return (
    <section className="mt-5">
      <div className="print:hidden">
        <RecordHeading key={`${bill.payments?.length}${bill.cancelledAt}`}>Receipt {bill.receiptNo}{bill.cancelledAt && ', cancelled'}</RecordHeading>
        {location.state?.saved && !problem && !bill.cancelledAt && !paid && <p role="status" className="mt-1 text-sm text-sage">Bill saved.</p>}
        <p role="status" className="mt-1 text-sm">
          {bill.cancelledAt
            ? paid ? `The ${formatRupees(paid)} already paid stays on this record but no longer counts in any total. Refunds are not recorded here, so return the money to the patient by hand.` : 'Nothing was paid on this bill.'
            : due ? `${formatRupees(due)} is still due.` : 'Paid in full.'}
        </p>
        {!bill.cancelledAt && due > 0 && <>
          <h3 className="mt-5 font-serif text-lg font-semibold">Record a payment</h3>
          <p className="mt-1 text-sm text-ink-muted">Write down money you have already received. No online payment is taken here.</p>
          <PaymentForm key={bill.payments?.length ?? 0} due={due} onSave={recordPayment} />
        </>}
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <button type="button" onClick={() => window.print()} className={due > 0 ? secondaryButton : primaryButton}>Print receipt</button>
          {!bill.cancelledAt && !cancelling && <button type="button" autoFocus={kept} onClick={() => setCancelling(true)} className={secondaryButton}>Cancel bill</button>}
          <Link to={homeOf(patient.id)} className={textLink}>New bill and earlier ones</Link>
        </div>
        {cancelling && (
          <div className="mt-4 max-w-xl">
            <Confirm confirmLabel="Yes, cancel bill" keepLabel="Keep bill" onConfirm={cancel} onKeep={() => { setKept(true); setCancelling(false) }}
              question={<>
                <p>Cancel receipt {bill.receiptNo}? This cannot be undone. It keeps its number, stays in the list as cancelled, and is left out of all totals and dues.</p>
                {paid > 0 && <p className="mt-2 font-semibold">{formatRupees(paid)} has already been paid. Cancelling does not return it: give it back to the patient yourself.</p>}
              </>} />
          </div>
        )}
      </div>
      <ReceiptSheet bill={bill} patient={patient} />
    </section>
  )
}

function PatientBilling({ patient }: { patient: PatientCase }) {
  const { bills, updateClinic } = useClinic()
  const navigate = useNavigate()
  const [search] = useSearchParams()
  const billId = search.get('bill')
  const own = bills.filter((bill) => bill.caseId === patient.id).sort(newestFirst)

  if (billId) {
    const bill = own.find((row) => row.id === billId)
    return bill
      ? <OpenBill key={bill.id} bill={bill} patient={patient} />
      : <p role="alert" className="mt-5 text-sm">This bill was not found for this patient. <Link to={homeOf(patient.id)} className={textLink}>See this patient's bills</Link></p>
  }

  const save = (fees: NewBill) => {
    // The number is taken and the bill added in one change, so a number is never given out twice.
    updateClinic((current) => {
      if (current.bills.some((bill) => bill.id === fees.id)) return current
      const receiptNo = current.lastReceiptNo + 1
      return { ...current, lastReceiptNo: receiptNo, bills: [...current.bills, { ...fees, receiptNo, caseId: patient.id, date: dayInIndia(), payments: [], cancelledAt: null }] }
    })
    navigate(`${homeOf(patient.id)}?bill=${encodeURIComponent(fees.id)}`, { state: { saved: true } })
  }

  return <>
    <section aria-labelledby="new-bill-heading" className="mt-5">
      <h2 id="new-bill-heading" className="font-serif text-xl font-bold">New bill</h2>
      <BillForm onSave={save} />
    </section>
    <section aria-labelledby="bills-heading" className="mt-10">
      <h2 id="bills-heading" className="font-serif text-xl font-bold">Bills for this patient</h2>
      {own.length > 0 && <p className="mt-1 text-sm">Still due from this patient <strong className="tabular-nums">{formatRupees(totalDue(own))}</strong></p>}
      <BillList bills={own} empty="No bills for this patient yet." />
    </section>
  </>
}

export default function BillingPage() {
  const { caseId } = useParams()
  const { bills } = useClinic()
  const patientById = usePatients()
  const patient = caseId ? patientById(caseId) : undefined

  if (patient) return <>
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 print:hidden">
      <div className="min-w-0 break-words">
        <h1 className="font-serif text-3xl font-bold tracking-tight">Billing for {patient.caseLabel}</h1>
        <p className="mt-1 text-sm text-ink-muted">{patient.patientCode}</p>
      </div>
      <Link to="/clinic/billing" className={textLink}>Change patient</Link>
    </div>
    <PatientBilling key={patient.id} patient={patient} />
  </>

  return <>
    <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <h1 className="font-serif text-3xl font-bold tracking-tight">Billing</h1>
      <p className="text-sm">Still due from all patients <strong className="font-serif text-xl tabular-nums">{formatRupees(totalDue(bills))}</strong></p>
    </div>
    {caseId && <UnknownPatient />}
    <div className="mt-6 grid gap-10 lg:grid-cols-2">
      <PatientPicker path="billing" />
      <section aria-labelledby="recent-heading" className="min-w-0">
        <h2 id="recent-heading" className="font-serif text-xl font-bold">Recent bills</h2>
        <BillList bills={[...bills].sort(newestFirst).slice(0, 10)} nameOf={(bill) => patientById(bill.caseId)?.caseLabel} empty="No bills yet. Choose a patient to make one." />
      </section>
    </div>
  </>
}
