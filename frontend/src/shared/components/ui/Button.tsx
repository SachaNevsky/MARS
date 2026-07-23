import type { ButtonHTMLAttributes, ReactNode } from 'react'

type Variant = 'primary' | 'secondary' | 'success' | 'danger'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-blue-600 text-white hover:bg-blue-700',
  secondary: 'bg-purple-200 text-purple-900 hover:bg-purple-300',
  success: 'bg-green-600 text-white hover:bg-green-700',
  danger: 'bg-red-200 text-red-900 hover:bg-red-300',
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  icon?: ReactNode
  iconPosition?: 'left' | 'right'
  children: ReactNode
}

export function Button({
  variant = 'primary',
  icon,
  iconPosition = 'left',
  children,
  className = '',
  ...rest
}: ButtonProps) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2.5 text-base font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 sm:text-lg ${VARIANTS[variant]} ${className}`}
      {...rest}
    >
      {icon && iconPosition === 'left' && (
        <span aria-hidden className="shrink-0">
          {icon}
        </span>
      )}
      {children}
      {icon && iconPosition === 'right' && (
        <span aria-hidden className="shrink-0">
          {icon}
        </span>
      )}
    </button>
  )
}
