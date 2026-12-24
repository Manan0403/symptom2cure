import { useRef, useState } from 'react'
import type { Payment } from '../types'
import { ErrorText, inputClass, newId, primaryButton } from '../prescription/clinicParts'
import { formatRupees, parseRupees } from './money'

interface AmountFieldProps {
  id: string
  label: string
  value: string
  error?: string
  onChange: (value: string) => void
}

function AmountField({ id, label, value, error, onChange }: AmountFieldProps) {
  return (
    <div>
      <label htmlFor={id} className="text-xs font-medium text-ink-muted">{label}</label>
      <input id={id} inputMode="decimal" autoComplete="off" value={value} aria-invalid={Boolean(error)} aria-describedby={`${id}-error`} onChange={(event) => onChange(event.target.value)} className={`${inputClass} tabular-nums`} />
      <ErrorText id={`${id}-error`}>{error}</ErrorText>
    </div>
  )
}

export interface NewBill {
  /** Made when the form opens, so saving the same form twice adds one bill. */
  id: string
  consultationPaise: number
  medicinePaise: number
}

export function BillForm({ onSave }: { onSave: (bill: NewBill) => void }) {
  const [id] = useState(newId)
  const [consultation, setConsultation] = useState('')
  const [medicine, setMedicine] = useState('')
  const [checked, setChecked] = useState(false)
  const form = useRef<HTMLFormElement>(null)
  const fees = [parseRupees(consultation), parseRupees(medicine)]
  const errorOf = (index: number, text: string) => {
    if (!checked) return undefined
    return text.trim() ? fees[index].error : 'Enter an amount, or 0 if there is no fee.'
  }
  const total = fees[0].error === undefined && fees[1].error === undefined ? fees[0].paise + fees[1].paise : null

  const save = () => {
    setChecked(true)
    if (total) onSave({ id, consultationPaise: fees[0].paise!, medicinePaise: fees[1].paise! })
    else form.current?.querySelector<HTMLElement>(fees[0].error || total === 0 ? '#consultation' : '#medicine')?.focus()
  }

  return (
    <form ref={form} noValidate onSubmit={(event) => { event.preventDefault(); save() }} className="mt-4 max-w-xl">
      <div className="grid gap-3 sm:grid-cols-2">
        <AmountField id="consultation" label="Consultation fee in rupees" value={consultation} error={errorOf(0, consultation)} onChange={setConsultation} />
        <AmountField id="medicine" label="Medicine fee in rupees" value={medicine} error={errorOf(1, medicine)} onChange={setMedicine} />
      </div>
      <p className="mt-4 text-sm">{total === null ? 'The total appears when both fees are entered.' : <>Total <strong className="tabular-nums">{formatRupees(total)}</strong></>}</p>
      <p role="alert" className="mt-1 text-sm text-terracotta">{checked && total === 0 ? 'Not saved. A bill needs at least one fee above ₹0.' : ''}</p>
      <button type="submit" className={`mt-3 ${primaryButton}`}>Save bill</button>
    </form>
  )
}

const METHODS = [{ value: 'cash', label: 'Cash' }, { value: 'upi', label: 'UPI' }] as const

export function PaymentForm({ due, onSave }: { due: number; onSave: (payment: Omit<Payment, 'date'>) => void }) {
  const [id] = useState(newId)
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState<Payment['method'] | null>(null)
  const [checked, setChecked] = useState(false)
  const form = useRef<HTMLFormElement>(null)
  const parsed = parseRupees(amount)
  const amountError = parsed.error
    ?? (parsed.paise === 0 ? 'The payment must be more than ₹0.'
      : parsed.paise > due ? `Only ${formatRupees(due)} is due. Enter that much or less.` : undefined)

  const save = () => {
    setChecked(true)
    if (amountError === undefined && method) onSave({ id, method, amountPaise: parsed.paise! })
    else form.current?.querySelector<HTMLElement>(amountError === undefined ? '#method-cash' : '#payment')?.focus()
  }

  return (
    <form ref={form} noValidate onSubmit={(event) => { event.preventDefault(); save() }} className="mt-3 max-w-xl">
      <div className="grid gap-4 sm:grid-cols-2">
        <AmountField id="payment" label="Amount received in rupees" value={amount} error={checked ? amountError : undefined} onChange={setAmount} />
        <fieldset aria-describedby="method-error">
          <legend className="text-xs font-medium text-ink-muted">Paid by</legend>
          <div className="mt-1.5 flex gap-5 py-2.5 text-sm">
            {METHODS.map(({ value, label }) => (
              <label key={value} className="flex items-center gap-2">
                <input id={`method-${value}`} type="radio" name="method" checked={method === value} onChange={() => setMethod(value)} className="h-4 w-4 accent-sage focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2" />
                {label}
              </label>
            ))}
          </div>
          <ErrorText id="method-error">{checked && !method ? 'Choose cash or UPI.' : undefined}</ErrorText>
        </fieldset>
      </div>
      <button type="submit" className={`mt-3 ${primaryButton}`}>Record payment</button>
    </form>
  )
}
