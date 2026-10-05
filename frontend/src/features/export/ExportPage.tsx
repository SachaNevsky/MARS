// frontend/src/features/export/ExportPage.tsx

import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useExportPdf } from '@/features/export/api'
import { usePatient } from '@/features/patients/api'
import { useVisits } from '@/features/visits/api'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/components/ui/Button'
import { IconBack, IconExport } from '@/shared/components/ui/icons'
import { formatDate, fullName } from '@/shared/format'
import type { Patient } from '@/types/models'

type Scope = 'patient' | 'visit'

const OBJECT_URL_LIFETIME_MS = 60_000

export function ExportPage() {
    const { patientId } = useParams()
    if (!patientId) return <p>Missing patient id.</p>
    return <ExportLoader patientId={patientId} />
}

function ExportLoader({ patientId }: { patientId: string }) {
    const patientQuery = usePatient(patientId)

    if (patientQuery.isLoading) {
        return <p className="text-base text-gray-500">Loading...</p>
    }
    if (patientQuery.isError || !patientQuery.data) {
        return <p className="text-base text-red-600">Could not load patient.</p>
    }
    return <ExportView patient={patientQuery.data} />
}

function ExportView({ patient }: { patient: Patient }) {
    const [params, setParams] = useSearchParams()
    const visitId = params.get('visitId')
    const visitsQuery = useVisits(patient.id)
    const visits = visitsQuery.data ?? []
    const exportPdf = useExportPdf(patient.id)

    const scope: Scope = visitId ? 'visit' : 'patient'
    const selectedVisit = visits.find((v) => v.id === visitId) ?? null
    const visitNotFound =
        scope === 'visit' && !visitsQuery.isLoading && selectedVisit === null
    const canExport = scope === 'patient' || selectedVisit !== null

    const selectVisit = (id: string | null) =>
        setParams(id ? { visitId: id } : {}, { replace: true })

    const backTo = selectedVisit
        ? `/patients/${patient.id}/visits/${selectedVisit.id}`
        : `/patients/${patient.id}`

    const handleExport = () => {
        const tab = window.open('', '_blank')
        if (tab) tab.document.title = 'Generating PDF...'
        exportPdf.mutate(
            { visitId: selectedVisit?.id ?? null },
            {
                onSuccess: (url) => {
                    if (tab) tab.location.href = url
                    else window.location.assign(url)
                    window.setTimeout(
                        () => URL.revokeObjectURL(url),
                        OBJECT_URL_LIFETIME_MS,
                    )
                },
                onError: () => tab?.close(),
            },
        )
    }

    const exportError =
        exportPdf.error instanceof ApiError
            ? exportPdf.error.message
            : exportPdf.isError
                ? 'Could not generate the PDF. Try again.'
                : null

    return (
        <div className="space-y-4">
            <p>
                <Link
                    to={backTo}
                    className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
                >
                    <IconBack />
                    {selectedVisit ? 'Back to visit' : 'Back to patient'}
                </Link>
            </p>

            <div>
                <h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
                    Export data
                </h1>
                <p className="text-xl text-gray-700">{fullName(patient)}</p>
            </div>

            <section className="space-y-3 rounded-lg border border-gray-200 bg-white p-4">
                <fieldset>
                    <legend className="mb-2 text-base font-semibold text-gray-700 sm:text-lg">
                        Exporting
                    </legend>
                    <div className="flex flex-col gap-2 sm:flex-row sm:gap-6">
                        <label className="flex items-center gap-2 text-base sm:text-lg">
                            <input
                                type="radio"
                                name="export-scope"
                                checked={scope === 'patient'}
                                onChange={() => selectVisit(null)}
                                className="h-4 w-4"
                            />
                            <span className="text-gray-700">All visits</span>
                        </label>
                        <label className="flex items-center gap-2 text-base sm:text-lg">
                            <input
                                type="radio"
                                name="export-scope"
                                checked={scope === 'visit'}
                                disabled={visits.length === 0}
                                onChange={() => selectVisit(visits[0]?.id ?? null)}
                                className="h-4 w-4"
                            />
                            <span
                                className={
                                    visits.length === 0 ? 'text-gray-400' : 'text-gray-700'
                                }
                            >
                                Single visit
                            </span>
                        </label>
                        {scope === 'visit' &&
                            (visitsQuery.isLoading ? (
                                <p className="text-base text-gray-500">Loading visits...</p>
                            ) : (
                                <label className="block text-base sm:max-w-xs">
                                    <select
                                        value={selectedVisit?.id ?? ''}
                                        onChange={(e) => selectVisit(e.target.value)}
                                        className="w-full rounded border border-gray-300 px-3 py-2 text-base"
                                    >
                                        {selectedVisit === null && (
                                            <option value="" disabled>
                                                Choose a visit
                                            </option>
                                        )}
                                        {visits.map((visit) => (
                                            <option key={visit.id} value={visit.id}>
                                                {formatDate(visit.date)}
                                            </option>
                                        ))}
                                    </select>
                                </label>
                            ))
                        }
                        <div className="sm:ml-auto">
                            <Button
                                variant="secondary"
                                icon={<IconExport />}
                                onClick={handleExport}
                                disabled={!canExport || exportPdf.isPending}
                            >
                                {exportPdf.isPending ? 'Generating...' : 'Export PDF'}
                            </Button>
                        </div>
                    </div>
                </fieldset>

                {visitNotFound && !visitsQuery.isError && (
                    <p className="text-base text-red-600">
                        That visit could not be found.
                    </p>
                )}
                {visitsQuery.isError && (
                    <p className="text-base text-red-600">Could not load visits.</p>
                )}
                {exportError && (
                    <p className="text-base text-red-600">{exportError}</p>
                )}
            </section>
        </div>
    )
}