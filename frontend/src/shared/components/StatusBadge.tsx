// Renders a patient's clinical status as a coloured badge.
// The colour logic is ready for real values; until metrics exist, callers
// pass "TEMP" and it renders neutral grey.

type Status = 'improving' | 'plateau' | 'declining' | 'TEMP'

const STYLES: Record<Status, string> = {
  improving: 'bg-green-100 text-green-800',
  plateau: 'bg-yellow-100 text-yellow-800',
  declining: 'bg-red-100 text-red-800',
  TEMP: 'bg-gray-100 text-gray-600',
}

export function StatusBadge({ status }: { status: Status }) {
  const className = STYLES[status] ?? STYLES.TEMP
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${className}`}
    >
      {status}
    </span>
  )
}
