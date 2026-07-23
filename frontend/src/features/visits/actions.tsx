import type { ReactNode } from 'react'
import {
  IconAbduction,
  IconBoxes,
  IconComb,
  IconCup,
  IconExtension,
  IconFlexion,
  IconHand,
  IconShelf,
  IconShirt,
} from '@/shared/components/ui/icons'

export type ActionCategory = 'functional' | 'rom'

export interface ActionOption {
  value: string
  /** Name without the category prefix. */
  name: string
  category: ActionCategory
  icon: ReactNode
}

const PREFIX: Record<ActionCategory, string> = {
  functional: '[Func]',
  rom: '[RoM]',
}

export const ACTIONS: ActionOption[] = [
  // Functional tasks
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
  // Range of motion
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
  },
  {
    value: 'wrist_flexion',
    name: 'Wrist flexion',
    category: 'rom',
    icon: <IconHand />,
  },
  {
    value: 'wrist_extension',
    name: 'Wrist extension',
    category: 'rom',
    icon: <IconHand />,
  },
]

export const DEFAULT_ACTION = ACTIONS[0].value

export function actionLabel(value: string): string {
  const action = ACTIONS.find((a) => a.value === value)
  // Older records may hold values no longer in the list; show them raw
  // rather than hiding the analysis.
  if (!action) return value
  return `${PREFIX[action.category]} ${action.name}`
}

export function actionIcon(value: string): ReactNode {
  return ACTIONS.find((a) => a.value === value)?.icon ?? null
}

export const FUNCTIONAL_ACTIONS = ACTIONS.filter(
  (a) => a.category === 'functional',
)
export const ROM_ACTIONS = ACTIONS.filter((a) => a.category === 'rom')

export function actionName(value: string): string {
  return ACTIONS.find((a) => a.value === value)?.name ?? value
}