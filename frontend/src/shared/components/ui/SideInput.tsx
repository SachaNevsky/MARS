// frontend/src/shared/components/ui/SideInput.tsx

import type { Side } from '@/types/models'

const OPTIONS: { value: Side | null; label: string }[] = [
	{ value: 'left', label: 'Left' },
	{ value: 'right', label: 'Right' },
	{ value: null, label: 'Not recorded' },
]

export function SideInput({
	name,
	legend,
	value,
	onChange,
	allowUnset = true,
	legendClassName = 'mb-1 block text-base font-medium text-gray-700 sm:text-lg',
}: {
	name: string
	legend: string
	value: Side | null
	onChange: (value: Side | null) => void
	allowUnset?: boolean
	legendClassName?: string
}) {
	const options = allowUnset ? OPTIONS : OPTIONS.filter((o) => o.value !== null)
	return (
		<fieldset>
			<legend className={legendClassName}>{legend}</legend>
			<div className="flex flex-wrap gap-x-6 gap-y-2">
				{options.map((option) => (
					<label
						key={option.label}
						className="flex items-center gap-2 text-base text-gray-700 sm:text-lg"
					>
						<input
							type="radio"
							name={name}
							checked={value === option.value}
							onChange={() => onChange(option.value)}
							className="h-4 w-4"
						/>
						{option.label}
					</label>
				))}
			</div>
		</fieldset>
	)
}
