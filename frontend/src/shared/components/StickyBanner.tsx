// frontend/src/shared/components/StickyBanner.tsx

import { useEffect, useState, type ReactNode } from 'react'

export type BannerTone = 'pink' | 'green'

const TONE: Record<BannerTone, string> = {
    pink: 'border-pink-100 bg-pink-50',
    green: 'border-green-100 bg-green-50',
}

export function useScrolledPast() {
    const [marker, setMarker] = useState<Element | null>(null)
    const [past, setPast] = useState(false)

    useEffect(() => {
        if (!marker) return
        const observer = new IntersectionObserver(([entry]) => {
            setPast(
                !entry.isIntersecting &&
                entry.boundingClientRect.bottom < window.innerHeight / 2,
            )
        })
        observer.observe(marker)
        return () => observer.disconnect()
    }, [marker])

    return { markerRef: setMarker, past }
}

export function StickyBanner({
    visible,
    tone,
    children,
}: {
    visible: boolean
    tone: BannerTone
    children: ReactNode
}) {
    return (
        <div className="sticky top-0 z-20 h-0">
            <div
                aria-hidden={!visible}
                className={`rounded-b-lg border border-t-0 px-4 py-1.5 text-sm font-medium text-gray-800 shadow-sm transition duration-150 ${TONE[tone]} ${visible
                    ? 'translate-y-0 opacity-100'
                    : 'pointer-events-none -translate-y-1 opacity-0'
                    }`}
            >
                <p className="truncate">{children}</p>
            </div>
        </div>
    )
}