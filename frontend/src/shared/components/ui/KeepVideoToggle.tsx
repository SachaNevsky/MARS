import type { ReactNode } from 'react'
import { IconDelete, IconKeep } from '@/shared/components/ui/icons'

interface KeepVideoToggleProps {
  value: boolean
  onChange: (value: boolean) => void
  disabled?: boolean
  className?: string
  keepIcon?: ReactNode
  discardIcon?: ReactNode
  labelClassName?: string
}

export function KeepVideoToggle({
  value,
  onChange,
  disabled,
  className = '',
  keepIcon,
  discardIcon,
  labelClassName

}: KeepVideoToggleProps) {
  const icon = value
    ? (keepIcon ?? <IconKeep />)
    : (discardIcon ?? <IconDelete />)

  return (
    <div className={`flex flex-col gap-1 text-base sm:text-lg ${className}`}>
      <span className={`font-medium text-gray-700 ${labelClassName}`}>
        Keep video after processing?
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={value}
        disabled={disabled}
        onClick={() => onChange(!value)}
        className={`inline-flex w-full items-center justify-center gap-2 rounded-md border px-4 py-2.5 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${value
          ? 'border-green-700 bg-green-600 text-white hover:bg-green-700'
          : 'border-gray-400 bg-white text-gray-700 hover:bg-gray-50'
          }`}
      >
        <span aria-hidden className="shrink-0">
          {icon}
        </span>
        {value ? 'Keep' : 'Discard'}
      </button>
    </div>
  )
}
