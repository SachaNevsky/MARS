import { useState } from 'react'
import type { ReactNode } from 'react'
import { Button } from '@/shared/components/ui/Button'
import { IconCancel, IconDelete } from '@/shared/components/ui/icons'

interface ConfirmButtonProps {
  onConfirm: () => void
  label: string
  confirmLabel?: string
  pending?: boolean
  pendingLabel?: string
  /** Defaults to a bin, since this button is destructive by design. */
  icon?: ReactNode
}

export function ConfirmButton({
  onConfirm,
  label,
  confirmLabel = 'Confirm',
  pending = false,
  pendingLabel = 'Working...',
  icon,
}: ConfirmButtonProps) {
  const [confirming, setConfirming] = useState(false)
  const actionIcon = icon ?? <IconDelete />

  if (pending) {
    return (
      <Button variant="danger" icon={actionIcon} disabled>
        {pendingLabel}
      </Button>
    )
  }

  if (!confirming) {
    return (
      <Button
        variant="danger"
        icon={actionIcon}
        onClick={() => setConfirming(true)}
      >
        {label}
      </Button>
    )
  }

  return (
    <span className="flex flex-col gap-2 sm:flex-row sm:items-center">
      <span className="text-base text-gray-600">Are you sure?</span>
      <Button
        variant="danger"
        icon={actionIcon}
        onClick={() => {
          setConfirming(false)
          onConfirm()
        }}
      >
        {confirmLabel}
      </Button>
      <Button
        variant="secondary"
        icon={<IconCancel />}
        onClick={() => setConfirming(false)}
      >
        Cancel
      </Button>
    </span>
  )
}
