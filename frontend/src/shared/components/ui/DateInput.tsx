import { useState } from 'react'
import { Input } from '@/shared/components/ui/Input'
import { validateDateParts } from '@/shared/format'

interface DateInputProps {
  initialDay?: string
  initialMonth?: string
  initialYear?: string
  onChange: (iso: string | null) => void
}

export function DateInput({
  initialDay = '',
  initialMonth = '',
  initialYear = '',
  onChange,
}: DateInputProps) {
  const [day, setDay] = useState(initialDay)
  const [month, setMonth] = useState(initialMonth)
  const [year, setYear] = useState(initialYear)
  const [touched, setTouched] = useState(false)

  const result = validateDateParts(day, month, year)

  const update = (d: string, m: string, y: string) => {
    setDay(d)
    setMonth(m)
    setYear(y)
    const r = validateDateParts(d, m, y)
    onChange(r.ok && r.iso ? r.iso : null)
  }

  return (
    <div>
      <div className="flex gap-2">
        <div className="flex flex-col">
          <label
            htmlFor="dob-day"
            className="mb-1 text-xs font-medium text-gray-500"
          >
            Day
          </label>
          <Input
            id="dob-day"
            type="number"
            inputMode="numeric"
            placeholder="DD"
            value={day}
            min={1}
            max={31}
            onChange={(e) => update(e.target.value, month, year)}
            onBlur={() => setTouched(true)}
            className="w-16"
          />
        </div>
        <div className="flex flex-col">
          <label
            htmlFor="dob-month"
            className="mb-1 text-xs font-medium text-gray-500"
          >
            Month
          </label>
          <Input
            id="dob-month"
            type="number"
            inputMode="numeric"
            placeholder="MM"
            value={month}
            min={1}
            max={12}
            onChange={(e) => update(day, e.target.value, year)}
            onBlur={() => setTouched(true)}
            className="w-16"
          />
        </div>
        <div className="flex flex-col">
          <label
            htmlFor="dob-year"
            className="mb-1 text-xs font-medium text-gray-500"
          >
            Year
          </label>
          <Input
            id="dob-year"
            type="number"
            inputMode="numeric"
            placeholder="YYYY"
            value={year}
            min={1900}
            max={2100}
            onChange={(e) => update(day, month, e.target.value)}
            onBlur={() => setTouched(true)}
            className="w-24"
          />
        </div>
      </div>
      {touched && !result.ok && (
        <p className="mt-1 text-xs text-red-600">{result.error}</p>
      )}
    </div>
  )
}
