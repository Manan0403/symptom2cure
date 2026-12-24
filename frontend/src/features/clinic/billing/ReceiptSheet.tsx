import type { PatientCase } from '../../cases/CaseWorkspaceContext'
import { dayInIndia } from '../dates'
import type { Bill, Payment } from '../types'
import { formatDay, PrintSheet } from '../prescription/clinicParts'
import { billAmounts, formatRupees } from './money'

/** More payments than this are added up in one line, so that the receipt stays on one page. */
const LISTED_PAYMENTS = 12
const METHOD_LABEL: Record<Payment['method'], string> = { cash: 'Cash', upi: 'UPI' }

function Line({ label, paise, strong }: { label: string; paise: number; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 py-1.5 ${strong ? 'font-semibold' : ''}`}>
      <dt>{label}</dt><dd className="tabular-nums">{formatRupees(paise)}</dd>
    </div>
  )
}

export default function ReceiptSheet({ bill, patient }: { bill: Bill; patient: PatientCase }) {
  const { total, paid, due } = billAmounts(bill)
  const payments = bill.payments ?? []
  const earlier = payments.slice(0, -LISTED_PAYMENTS)
  return (
    <PrintSheet label="Receipt to print" title={`Receipt ${bill.receiptNo}`} patient={patient} demoNote="Demo, not a valid receipt"
      reference={<p>Bill date {formatDay(bill.date)}</p>}>
      {bill.cancelledAt && (
        <p className="mt-4 border-2 border-terracotta p-2 font-semibold text-terracotta">
          Cancelled on {formatDay(dayInIndia(new Date(bill.cancelledAt)))}. Nothing is due on this bill.
          {paid > 0 && ` ${formatRupees(paid)} was paid before it was cancelled.`}
        </p>
      )}
      <dl className="mt-4 divide-y divide-ink-border border-y border-archival">
        <Line label="Consultation fee" paise={bill.consultationPaise} />
        <Line label="Medicine fee" paise={bill.medicinePaise} />
        <Line label="Total" paise={total} strong />
      </dl>
      <h4 className="mt-5 font-semibold">Payments</h4>
      {payments.length ? (
        <dl className="mt-1 divide-y divide-ink-border border-y border-archival">
          {earlier.length > 0 && <Line label={`${earlier.length} earlier payment${earlier.length > 1 ? 's' : ''} (${[...new Set(earlier.map((payment) => METHOD_LABEL[payment.method]))].join(' and ')})`} paise={earlier.reduce((sum, payment) => sum + payment.amountPaise, 0)} />}
          {payments.slice(-LISTED_PAYMENTS).map((payment) => <Line key={payment.id} label={`${METHOD_LABEL[payment.method]}, ${formatDay(payment.date)}`} paise={payment.amountPaise} />)}
        </dl>
      ) : <p className="mt-1 text-ink-muted">No payment recorded.</p>}
      <dl className="mt-4">
        <Line label="Paid" paise={paid} strong />
        <Line label="Due" paise={due} strong />
      </dl>
    </PrintSheet>
  )
}
