import { useEffect, useState } from 'react'
import { dayInIndia } from '../dates'

/** Today in India. A page left open overnight moves to the new day by itself. */
export function useToday() {
  const [today, setToday] = useState(() => dayInIndia())
  useEffect(() => {
    const check = () => setToday(dayInIndia())
    const timer = window.setInterval(check, 15_000)
    document.addEventListener('visibilitychange', check)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', check)
    }
  }, [])
  return today
}
