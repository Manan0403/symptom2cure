export const BOOK_CODES = ['KENT', 'BOERICKE_REP']

/** Marks a case history entry that was ranked on both books. */
export const COMBINED_CODE = 'KENT+BOERICKE_REP'

const NAMES: Record<string, string> = { KENT: 'Kent', BOERICKE_REP: 'Boericke' }

export const bookName = (code: string) => NAMES[code] ?? code
export const bookLetter = (code: string) => bookName(code).charAt(0)
