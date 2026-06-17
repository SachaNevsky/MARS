// Format an ISO date string (yyyy-mm-dd) from the API for display as
// "08 June 2026". Storage and transport always use ISO; we only reformat
// at display time.

const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
]

export function formatDate(isoDate: string): string {
  // Parse parts directly to avoid timezone shifts from Date(date-only-string).
  const [year, month, day] = isoDate.split('-')
  if (!year || !month || !day) return isoDate // fallback if unexpected format

  const monthIndex = Number(month) - 1
  const monthName = MONTHS[monthIndex]
  if (monthName === undefined) return isoDate

  // Strip any leading zero from the day for natural reading ("8 June" not "08 June").
  const dayNum = Number(day)
  return `${dayNum} ${monthName} ${year}`
}


// Calculate age in whole years from an ISO date of birth (yyyy-mm-dd).
export function calculateAge(isoDateOfBirth: string): number | null {
  const [year, month, day] = isoDateOfBirth.split('-').map(Number)
  if (!year || !month || !day) return null

  const today = new Date()
  let age = today.getFullYear() - year
  // Subtract a year if this year's birthday hasn't occurred yet.
  const monthDiff = today.getMonth() + 1 - month
  if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < day)) {
    age -= 1
  }
  return age
}


// Whole hours since a given ISO date (yyyy-mm-dd), for "last session".
// Returns null if the input is unparseable.
export function hoursSince(isoDate: string): number | null {
  const [year, month, day] = isoDate.split('-').map(Number)
  if (!year || !month || !day) return null
  const then = new Date(year, month - 1, day)
  const diffMs = Date.now() - then.getTime()
  if (diffMs < 0) return 0
  return Math.floor(diffMs / (1000 * 60 * 60))
}


// Format an ISO datetime string (from the API, e.g. "2026-06-08T14:30:00Z")
// for display as "8 June 2026, 14:30". Used for created/updated timestamps.
export function formatDateTime(isoDateTime: string): string {
  const date = new Date(isoDateTime)
  if (Number.isNaN(date.getTime())) return isoDateTime

  const day = date.getDate()
  const monthName = MONTHS[date.getMonth()]
  const year = date.getFullYear()
  const hours = String(date.getHours()).padStart(2, '0')
  const minutes = String(date.getMinutes()).padStart(2, '0')
  return `${day} ${monthName} ${year}, ${hours}:${minutes}`
}


// Normalise a word's case only when it's all-lowercase or all-uppercase
// (e.g. "mary" or "MARY" -> "Mary"). Mixed-case names like "O'Brian" or
// "McDonald" are assumed intentional and left untouched.
function capitalise(word: string): string {
  if (word.length === 0) return word
  const isAllLower = word === word.toLowerCase()
  const isAllUpper = word === word.toUpperCase()
  if (isAllLower || isAllUpper) {
    return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase()
  }
  return word
}

// Always display a patient's name as "Firstname Lastname", capitalised.
export function fullName(p: { first_name: string; last_name: string }): string {
  return `${capitalise(p.first_name)} ${capitalise(p.last_name)}`.trim()
}


// --- Date input validation (day/month/year fields) ---

export function daysInMonth(year: number, month: number): number {
  // month is 1-12. Day 0 of the next month is the last day of this month.
  return new Date(year, month, 0).getDate()
}

export interface DateValidationResult {
  ok: boolean
  iso?: string // yyyy-mm-dd, present when ok
  error?: string
}

// Validate day/month/year strings and convert to an ISO date (yyyy-mm-dd).
export function validateDateParts(
  dayStr: string,
  monthStr: string,
  yearStr: string,
): DateValidationResult {
  if (dayStr === '' || monthStr === '' || yearStr === '') {
    return { ok: false, error: 'Enter day, month, and year.' }
  }
  const day = Number(dayStr)
  const month = Number(monthStr)
  const year = Number(yearStr)

  if (
    !Number.isInteger(day) ||
    !Number.isInteger(month) ||
    !Number.isInteger(year)
  ) {
    return { ok: false, error: 'Date fields must be whole numbers.' }
  }
  if (month < 1 || month > 12) {
    return { ok: false, error: 'Month must be between 1 and 12.' }
  }
  if (year < 1900 || year > 2100) {
    return { ok: false, error: 'Year must be between 1900 and 2100.' }
  }
  const maxDay = daysInMonth(year, month)
  if (day < 1 || day > maxDay) {
    return {
      ok: false,
      error: `Day must be between 1 and ${maxDay} for that month.`,
    }
  }
  const iso = `${String(year).padStart(4, '0')}-${String(month).padStart(
    2,
    '0',
  )}-${String(day).padStart(2, '0')}`
  return { ok: true, iso }
}

// Split an ISO date (yyyy-mm-dd) into day/month/year strings, for seeding
// the edit form's date fields.
export function isoToDateParts(iso: string): {
  day: string
  month: string
  year: string
} {
  const [year = '', month = '', day = ''] = iso.split('-')
  // Strip leading zeros for display in the numeric inputs.
  return {
    day: day ? String(Number(day)) : '',
    month: month ? String(Number(month)) : '',
    year: year ? String(Number(year)) : '',
  }
}
