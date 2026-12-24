import { useEffect, useRef } from 'react'

const buttonBase = 'rounded-lg px-4 py-2.5 text-sm font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2'
export const primaryButton = `${buttonBase} bg-sage text-paper-50 hover:bg-sage-hover`
export const quietButton = `${buttonBase} border border-archival bg-paper-50 text-ink hover:bg-paper-200`
export const textLink = 'rounded underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-sage'

/** Moves keyboard and screen-reader focus to a heading when the content under it is replaced. */
export function useFocusOnChange(value: unknown) {
  const ref = useRef<HTMLHeadingElement>(null)
  const previous = useRef(value)
  useEffect(() => {
    if (previous.current === value) return
    previous.current = value
    ref.current?.focus()
  }, [value])
  return ref
}
