import type { Bill } from '../types'

/** Rupees with two decimals, worked out from whole paise. */
export function formatRupees(paise: number) {
  return `₹${Math.floor(paise / 100).toLocaleString('en-IN')}.${String(paise % 100).padStart(2, '0')}`
}

export type ParsedAmount = { paise: number; error?: undefined } | { paise?: undefined; error: string }

/** Reads rupees typed by hand. Works on the digits, so nothing is rounded. */
export function parseRupees(text: string): ParsedAmount {
  const typed = text.trim().replace(/^₹\s*/, '')
  if (!typed) return { error: 'Enter an amount.' }
  if (/^[-−–]/.test(typed)) return { error: 'The amount cannot be negative.' }
  if (!/^[\d.,]+$/.test(typed)) return { error: 'Use only the digits 0 to 9, for example 500 or 500.50.' }
  const [whole, paise = '', ...rest] = typed.split('.')
  if (rest.length || paise.includes(',') || !(whole || paise)) return { error: 'This is not an amount. Write it like 500 or 500.50.' }
  if (paise.length > 2) return { error: 'Use at most two digits after the decimal point.' }
  if (whole.includes(',') && !/^\d{1,3}(,\d{2,3})*,\d{3}$/.test(whole)) return { error: 'Check the commas. Write it like 1,200 or 1200.' }
  const rupees = whole.replaceAll(',', '').replace(/^0+/, '')
  if (rupees.length > 6) return { error: 'The amount is too large. The most is ₹9,99,999.99.' }
  return { paise: Number(rupees) * 100 + Number(paise.padEnd(2, '0')) }
}

/** Everything about a bill's money comes from its fees and payments; none of it is stored. */
export function billAmounts(bill: Bill) {
  const total = bill.consultationPaise + bill.medicinePaise
  const paid = (bill.payments ?? []).reduce((sum, payment) => sum + payment.amountPaise, 0)
  return { total, paid, due: bill.cancelledAt ? 0 : total - paid }
}

export const totalDue = (bills: Bill[]) => bills.reduce((sum, bill) => sum + billAmounts(bill).due, 0)
