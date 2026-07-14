import type { ReactNode } from 'react'

interface KeepVideoToggleProps {
  value: boolean
  onChange: (value: boolean) => void
  disabled?: boolean
  /** Extra classes for the wrapper (e.g. `flex-1` to fill a row). */
  className?: string
  /** Optional icons for each state (e.g. a check and a bin). */
  keepIcon?: ReactNode
  discardIcon?: ReactNode
}

// A two-state toggle rather than a checkbox: the outcome is destructive
// (the video is deleted), so the current state should be unmistakable.
export function KeepVideoToggle({
  value,
  onChange,
  disabled,
  className = '',
  keepIcon,
  discardIcon,
}: KeepVideoToggleProps) {
  const icon = value ? keepIcon : discardIcon

  return (
    <div className={`flex flex-col gap-1 text-base sm:text-lg ${className}`}>
      <span className="font-medium text-gray-700">
        Keep video after processing?
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={value}
        disabled={disabled}
        onClick={() => onChange(!value)}
        className={`inline-flex w-full items-center justify-center gap-2 rounded-md border px-4 py-2.5 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${
          value
            ? 'border-green-700 bg-green-600 text-white hover:bg-green-700'
            : 'border-gray-400 bg-white text-gray-700 hover:bg-gray-50'
        }`}
      >
        <span aria-hidden className="shrink-0">
          {icon ?? (
            <span
              className={`inline-block h-3 w-3 rounded-full ${
                value ? 'bg-white' : 'bg-gray-400'
              }`}
            />
          )}
        </span>
        {value ? 'Keep' : 'Discard'}
      </button>
    </div>
  )
}
