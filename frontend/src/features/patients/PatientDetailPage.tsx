import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient } from '@/features/patients/api'
import { useVisits } from '@/features/visits/api'
import { Button } from '@/shared/components/ui/Button'
import { calculateAge, formatDate, fullName } from '@/shared/format'
import type { Patient } from '@/types/models'

export function PatientDetailPage() {
  const { patientId } = useParams()
  if (!patientId) return <p>Missing patient id.</p>
  return <PatientDetail patientId={patientId} />
}

function PatientDetail({ patientId }: { patientId: string }) {
  const patientQuery = usePatient(patientId)

  if (patientQuery.isLoading) {
    return <p className="text-base text-gray-500">Loading...</p>
  }
  if (patientQuery.isError || !patientQuery.data) {
    return <p className="text-base text-red-600">Could not load patient.</p>
  }
  return <PatientDetailView patient={patientQuery.data} />
}

function PatientDetailView({ patient }: { patient: Patient }) {
  const navigate = useNavigate()
  const visitsQuery = useVisits(patient.id)

  const age = calculateAge(patient.date_of_birth)
  const visits = visitsQuery.data ?? []

  return (
    <div className="space-y-6">
      <p>
        <Link
          to="/"
          className="text-base text-blue-700 hover:underline sm:text-lg"
        >
          ← All patients
        </Link>
      </p>

      {/* Patient information */}
      <div className="flex items-start gap-4">
        <div
          className="h-12 w-12 shrink-0 rounded-full bg-gray-300 sm:h-14 sm:w-14"
          aria-hidden
        />
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
            {fullName(patient)}
          </h1>
          <p className="text-base text-gray-500">
            {age !== null ? `${age} years` : '-'} · DOB{' '}
            {formatDate(patient.date_of_birth)}
          </p>
          <Link to={`/patients/${patient.id}/edit`}>
            <Button className="mt-2">Edit details</Button>
          </Link>
        </div>
      </div>

      {/* Results over time (placeholder) */}
      <section className="rounded-lg border border-gray-200 bg-white p-4">
        <h2 className="mb-2 text-base font-semibold text-gray-700 sm:text-lg">
          Results over time
        </h2>
        <p className="rounded-lg border border-dashed border-gray-300 p-6 text-center text-base text-gray-400">
          Progress charts here.
        </p>
      </section>

      {/* Start new assessment */}
      <Button
        onClick={() => navigate(`/patients/${patient.id}/assessment/new`)}
        className="w-full py-4"
      >
        Start New Arm Movement Assessment
      </Button>

      {/* Previous visits */}
      <section>
        <h2 className="mb-3 text-lg font-semibold text-gray-900 sm:text-xl">
          Previous visits
        </h2>

        {visitsQuery.isLoading && (
          <p className="text-base text-gray-500">Loading...</p>
        )}
        {visits.length === 0 && !visitsQuery.isLoading && (
          <p className="rounded-lg border border-dashed border-gray-300 p-4 text-base text-gray-500">
            No visits yet.
          </p>
        )}
        {visits.length > 0 && (
          <ul className="space-y-3">
            {visits.map((visit) => (
              <li key={visit.id}>
                <Link
                  to={`/patients/${patient.id}/visits/${visit.id}`}
                  className="block rounded-lg border border-gray-200 bg-white px-4 py-4 hover:border-blue-400 hover:bg-blue-50"
                >
                  <span className="text-base font-medium text-gray-900 sm:text-lg">
                    {formatDate(visit.date)}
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
