import { useState } from 'react'
import { Button } from '@/shared/components/ui/Button'

interface ConfirmButtonProps {
  onConfirm: () => void
  label: string
  confirmLabel?: string
  pending?: boolean
  pendingLabel?: string
}

export function ConfirmButton({
  onConfirm,
  label,
  confirmLabel = 'Confirm',
  pending = false,
  pendingLabel = 'Working...',
}: ConfirmButtonProps) {
  const [confirming, setConfirming] = useState(false)

  if (pending) {
    return (
      <Button variant="danger" disabled>
        {pendingLabel}
      </Button>
    )
  }

  if (!confirming) {
    return (
      <Button variant="danger" onClick={() => setConfirming(true)}>
        {label}
      </Button>
    )
  }

  return (
    <span className="inline-flex items-center gap-2">
      <span className="text-sm text-gray-600">Are you sure?</span>
      <Button
        variant="danger"
        onClick={() => {
          setConfirming(false)
          onConfirm()
        }}
      >
        {confirmLabel}
      </Button>
      <Button variant="secondary" onClick={() => setConfirming(false)}>
        Cancel
      </Button>
    </span>
  )
}
