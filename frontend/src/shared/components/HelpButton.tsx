// frontend/src/shared/components/HelpButton.tsx

import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'

export type TooltipAlign = 'start' | 'end'

const VIEWPORT_MARGIN = 16
const TOOLTIP_GAP = 4

interface Position {
    top: number
    left: number
}

export function HelpButton({
    label,
    lines,
    align = 'start',
}: {
    label: string
    lines: string[]
    align?: TooltipAlign
}) {
    const [open, setOpen] = useState(false)
    const [position, setPosition] = useState<Position | null>(null)
    const containerRef = useRef<HTMLSpanElement>(null)
    const buttonRef = useRef<HTMLButtonElement>(null)
    const tooltipRef = useRef<HTMLSpanElement>(null)
    const tooltipId = useId()

    useEffect(() => {
        if (!open) return
        const handlePointerDown = (event: PointerEvent) => {
            if (
                event.target instanceof Node &&
                containerRef.current?.contains(event.target)
            ) {
                return
            }
            setOpen(false)
        }
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'Escape') setOpen(false)
        }
        document.addEventListener('pointerdown', handlePointerDown)
        document.addEventListener('keydown', handleKeyDown)
        return () => {
            document.removeEventListener('pointerdown', handlePointerDown)
            document.removeEventListener('keydown', handleKeyDown)
        }
    }, [open])

    useLayoutEffect(() => {
        if (!open) {
            setPosition(null)
            return
        }
        const place = () => {
            const button = buttonRef.current
            const tooltip = tooltipRef.current
            if (!button || !tooltip) return
            const anchor = button.getBoundingClientRect()
            const width = tooltip.offsetWidth
            const viewportWidth = document.documentElement.clientWidth
            const preferred = align === 'end' ? anchor.right - width : anchor.left
            const left = Math.max(
                VIEWPORT_MARGIN,
                Math.min(preferred, viewportWidth - VIEWPORT_MARGIN - width),
            )
            setPosition({ top: anchor.bottom + TOOLTIP_GAP, left })
        }
        place()
        window.addEventListener('scroll', place, true)
        window.addEventListener('resize', place)
        return () => {
            window.removeEventListener('scroll', place, true)
            window.removeEventListener('resize', place)
        }
    }, [open, align])

    return (
        <span ref={containerRef} className="relative inline-flex shrink-0">
            <button
                ref={buttonRef}
                type="button"
                onClick={() => setOpen((o) => !o)}
                aria-label={`About ${label}`}
                aria-expanded={open}
                aria-describedby={open ? tooltipId : undefined}
                className="inline-flex h-5 w-5 items-center justify-center rounded-full border border-gray-400 text-xs font-semibold leading-none text-gray-600 hover:border-blue-500 hover:text-blue-600"
            >
                ?
            </button>
            {open && (
                <span
                    ref={tooltipRef}
                    id={tooltipId}
                    role="tooltip"
                    style={{
                        top: position?.top ?? 0,
                        left: position?.left ?? 0,
                        visibility: position ? 'visible' : 'hidden',
                    }}
                    className="fixed z-50 w-max max-w-[min(18rem,calc(100vw-2rem))] whitespace-normal rounded-md bg-gray-900 px-3 py-2 text-left text-sm font-normal normal-case tracking-normal text-white shadow-lg"
                >
                    {lines.map((line, index) => (
                        <span
                            key={line}
                            className={index === 0 ? 'block' : 'mt-1 block text-white'}
                        >
                            {line}
                        </span>
                    ))}
                </span>
            )}
        </span>
    )
}