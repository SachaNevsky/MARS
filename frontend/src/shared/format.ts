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
