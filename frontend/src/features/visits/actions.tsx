// frontend/src/features/visits/actions.tsx

import type { ReactNode } from 'react'
import {
	IconAbduction,
	IconBoxes,
	IconComb,
	IconCup,
	IconExtension,
	IconFlexion,
	IconShelf,
	IconShirt,
} from '@/shared/components/ui/icons'

export type ActionCategory = 'functional' | 'rom'

export interface ActionOption {
	value: string
	name: string
	category: ActionCategory
	icon: ReactNode
	hidden?: boolean
}

const PREFIX: Record<ActionCategory, string> = {
	functional: '[Func]',
	rom: '[RoM]',
}

export const ACTIONS: ActionOption[] = [
	{
		value: 'drink_cup',
		name: 'Drinking from a cup',
		category: 'functional',
		icon: <IconCup />,
	},
	{
		value: 'reach_shelf',
		name: 'Reaching to shelf',
		category: 'functional',
		icon: <IconShelf />,
	},
	{
		value: 'pick_up_cup',
		name: 'Pick up a cup',
		category: 'functional',
		icon: <IconCup />,
	},
	{
		value: 'comb_hair',
		name: 'Comb hair',
		category: 'functional',
		icon: <IconComb />,
	},
	{
		value: 'button_shirt',
		name: 'Button up shirt',
		category: 'functional',
		icon: <IconShirt />,
	},
	{
		value: 'box_and_block',
		name: 'Box and block test',
		category: 'functional',
		icon: <IconBoxes />,
	},
	{
		value: 'shoulder_flexion',
		name: 'Shoulder flexion',
		category: 'rom',
		icon: <IconFlexion />,
	},
	{
		value: 'shoulder_extension',
		name: 'Shoulder extension',
		category: 'rom',
		icon: <IconExtension />,
		hidden: true,
	},
	{
		value: 'shoulder_abduction',
		name: 'Shoulder abduction',
		category: 'rom',
		icon: <IconAbduction />,
	},
	{
		value: 'elbow_flexion',
		name: 'Elbow flexion',
		category: 'rom',
		icon: <IconFlexion />,
	},
	{
		value: 'elbow_extension',
		name: 'Elbow extension',
		category: 'rom',
		icon: <IconExtension />,
		hidden: true,
	},
]

export const DEFAULT_ACTION = ACTIONS[0].value

export function actionLabel(value: string): string {
	const action = ACTIONS.find((a) => a.value === value)
	if (!action) return value
	return `${PREFIX[action.category]} ${action.name}`
}

export function actionIcon(value: string): ReactNode {
	return ACTIONS.find((a) => a.value === value)?.icon ?? null
}

export const FUNCTIONAL_ACTIONS = ACTIONS.filter(
	(a) => a.category === 'functional' && !a.hidden,
)
export const ROM_ACTIONS = ACTIONS.filter((a) => a.category === 'rom' && !a.hidden)

export function isSelectableAction(value: string): boolean {
	return ACTIONS.find((a) => a.value === value)?.hidden !== true
}

export function actionName(value: string): string {
	return ACTIONS.find((a) => a.value === value)?.name ?? value
}

export const ACTION_CATEGORY_LABEL: Record<ActionCategory, string> = {
	functional: 'Functional tasks',
	rom: 'Range of motion',
}

const CATEGORY_ORDER: ActionCategory[] = ['functional', 'rom']

export interface ActionGroup {
	label: string
	values: string[]
}

export function groupActions(values: string[]): ActionGroup[] {
	const present = new Set(values)
	const known = new Set(ACTIONS.map((a) => a.value))
	const groups: ActionGroup[] = CATEGORY_ORDER.map((category) => ({
		label: ACTION_CATEGORY_LABEL[category],
		values: ACTIONS.filter(
			(a) => a.category === category && present.has(a.value),
		).map((a) => a.value),
	}))
	groups.push({
		label: 'Other',
		values: [...present].filter((value) => !known.has(value)).sort(),
	})
	return groups.filter((group) => group.values.length > 0)
}

export function orderActions(values: string[]): string[] {
	return groupActions(values).flatMap((group) => group.values)
}