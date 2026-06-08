import { useState } from 'react'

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
  pendingLabel = 'Working…',
}: ConfirmButtonProps) {
  const [confirming, setConfirming] = useState(false)

  if (pending) {
    return (
      <button disabled style={{ color: 'crimson' }}>
        {pendingLabel}
      </button>
    )
  }

  if (!confirming) {
    return (
      <button onClick={() => setConfirming(true)} style={{ color: 'crimson' }}>
        {label}
      </button>
    )
  }

  return (
    <span style={{ display: 'inline-flex', gap: '0.5rem', alignItems: 'center' }}>
      <span>Are you sure?</span>
      <button
        onClick={() => {
          setConfirming(false)
          onConfirm()
        }}
        style={{ color: 'crimson' }}
      >
        {confirmLabel}
      </button>
      <button onClick={() => setConfirming(false)}>Cancel</button>
    </span>
  )
}
