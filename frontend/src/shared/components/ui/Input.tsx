import type { InputHTMLAttributes } from 'react'

export function Input({
  className = '',
  ...rest
}: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={`rounded-md border border-gray-800 px-3 py-2.5 text-base outline-none focus:border-blue-600 focus:ring-1 focus:ring-blue-600 sm:text-lg ${className}`}
      {...rest}
    />
  )
}
