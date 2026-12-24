const indianDay = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata', year: 'numeric', month: '2-digit', day: '2-digit' })

/** Calendar day in India as `YYYY-MM-DD`, whatever the computer's own time zone is. */
export function dayInIndia(at: Date = new Date()) {
  return indianDay.format(at)
}

export function addDays(day: string, count: number) {
  const date = new Date(`${day}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + count)
  return date.toISOString().slice(0, 10)
}
