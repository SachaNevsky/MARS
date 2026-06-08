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
