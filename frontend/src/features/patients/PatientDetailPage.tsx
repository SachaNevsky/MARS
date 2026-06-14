import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient } from '@/features/patients/api'
import { useVisits } from '@/features/visits/api'
import { StatusBadge } from '@/shared/components/StatusBadge'
import { Button } from '@/shared/components/ui/Button'
import { calculateAge, formatDate, formatDateTime } from '@/shared/format'
import type { Patient } from '@/types/models'

function patientWard(): string {
  return 'TEMP'
}

export function PatientDetailPage() {
  const { patientId } = useParams()
  if (!patientId) return <p>Missing patient id.</p>
  return <PatientDetail patientId={patientId} />
}

function PatientDetail({ patientId }: { patientId: string }) {
  const patientQuery = usePatient(patientId)

  if (patientQuery.isLoading) return <p className="text-gray-500">Loading…</p>
  if (patientQuery.isError || !patientQuery.data) {
    return <p className="text-red-600">Could not load patient.</p>
  }
  return <PatientDetailView patient={patientQuery.data} />
}

function PatientDetailView({ patient }: { patient: Patient }) {
  const navigate = useNavigate()
  const visitsQuery = useVisits(patient.id)

  const handleStartAssessment = () => {
    // Navigate to a blank assessment page. Nothing is saved until the
    // clinician actually enters something — so backing out leaves no record.
    navigate(`/patients/${patient.id}/assessment/new`)
  }

  const age = calculateAge(patient.date_of_birth)
  const visits = visitsQuery.data ?? []
  const latestVisit = visits[0]

  return (
    <div className="space-y-6">
      <p>
        <Link to="/" className="text-sm text-blue-700 hover:underline">
          ← All patients
        </Link>
      </p>

      {/* Header row: identity on the left, overview cards on the right */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-stretch">
        {/* Identity */}
        <div className="flex items-center gap-4 lg:w-1/3">
          <div className="h-14 w-14 shrink-0 rounded-full bg-gray-300" aria-hidden />
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{patient.name}</h1>
            <p className="text-sm text-gray-500">
              {age !== null ? `${age} years` : '—'}
            </p>
            <p className="text-sm text-gray-500">
              DOB {formatDate(patient.date_of_birth)}
            </p>
            <p className="text-sm text-gray-500">Ward {patientWard()}</p>
          </div>
        </div>

        {/* Overview cards, beside the identity */}
        <div className="grid flex-1 grid-cols-1 gap-4 md:grid-cols-2">
          <section className="rounded-lg border border-gray-200 bg-white p-4">
            <h2 className="mb-2 text-sm font-semibold text-gray-700">
              Latest progress
            </h2>
            {latestVisit ? (
              <p className="text-sm text-gray-600">
                Last assessment {formatDate(latestVisit.date)}
              </p>
            ) : (
              <p className="text-sm text-gray-500">No assessments yet.</p>
            )}
            <div className="mt-2">
              <span className="mr-2 text-sm text-gray-500">
                Current status:
              </span>
              <StatusBadge status="TEMP" />
            </div>
          </section>

          <section className="rounded-lg border border-gray-200 bg-white p-4">
            <h2 className="mb-2 text-sm font-semibold text-gray-700">
              Upcoming sessions
            </h2>
            <p className="text-sm text-gray-500">TEMP</p>
          </section>
        </div>
      </div>

      {/* Assessment history */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900">
            Assessment History
          </h2>
          <Button onClick={handleStartAssessment}>
            Start New Arm Movement Assessment
          </Button>
        </div>

        {visitsQuery.isLoading && (
          <p className="text-sm text-gray-500">Loading…</p>
        )}
        {visits.length === 0 && !visitsQuery.isLoading && (
          <p className="rounded-lg border border-dashed border-gray-300 p-4 text-sm text-gray-500">
            No assessments yet.
          </p>
        )}
        {visits.length > 0 && (
          <ul className="space-y-3">
            {visits.map((visit) => (
              <li key={visit.id}>
                <Link
                  to={`/patients/${patient.id}/visits/${visit.id}`}
                  className="flex items-center justify-between rounded-lg border border-gray-200 bg-white px-4 py-3 hover:border-blue-400 hover:bg-blue-50"
                >
                  <span>
                    <span className="block text-sm font-medium text-gray-900">
                      {formatDate(visit.date)}
                    </span>
                    <span className="block text-xs text-gray-500">
                      Last updated {formatDateTime(visit.updated_at)}
                    </span>
                  </span>
                  <span className="text-xs text-gray-500">
                    {visit.notes ? 'Note recorded' : 'No note'}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
