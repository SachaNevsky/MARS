import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient, useUpdatePatient } from '@/features/patients/api'
import { Button } from '@/shared/components/ui/Button'
import { DateInput } from '@/shared/components/ui/DateInput'
import { Input } from '@/shared/components/ui/Input'
import { isoToDateParts } from '@/shared/format'
import type { Patient } from '@/types/models'

export function EditPatientPage() {
  const { patientId } = useParams()
  if (!patientId) return <p>Missing patient id.</p>
  return <EditPatientLoader patientId={patientId} />
}

function EditPatientLoader({ patientId }: { patientId: string }) {
  const patientQuery = usePatient(patientId)

  if (patientQuery.isLoading) return <p className="text-gray-500">Loading…</p>
  if (patientQuery.isError || !patientQuery.data) {
    return <p className="text-red-600">Could not load patient.</p>
  }
  return <EditPatientForm patient={patientQuery.data} />
}

function EditPatientForm({ patient }: { patient: Patient }) {
  const navigate = useNavigate()
  const updatePatient = useUpdatePatient(patient.id)

  const initialParts = isoToDateParts(patient.date_of_birth)

  const [firstName, setFirstName] = useState(patient.first_name)
  const [lastName, setLastName] = useState(patient.last_name)
  const [dob, setDob] = useState<string | null>(patient.date_of_birth)
  const [ward, setWard] = useState(patient.ward)
  const [participantCode, setParticipantCode] = useState(
    patient.participant_code,
  )

  const handleSubmit = (e: SyntheticEvent) => {
    e.preventDefault()
    if (!dob) return
    updatePatient.mutate(
      {
        first_name: firstName,
        last_name: lastName,
        date_of_birth: dob,
        ward,
        participant_code: participantCode,
      },
      {
        onSuccess: () => navigate(`/patients/${patient.id}`),
      },
    )
  }

  return (
    <div className="max-w-md">
      <p>
        <Link
          to={`/patients/${patient.id}`}
          className="text-sm text-blue-700 hover:underline"
        >
          ← Back to patient
        </Link>
      </p>
      <h1 className="mb-4 mt-2 text-2xl font-bold text-gray-900">
        Edit patient
      </h1>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="flex gap-3">
          <div className="flex-1">
            <label
              htmlFor="firstName"
              className="mb-1 block text-sm font-medium text-gray-700"
            >
              First name
            </label>
            <Input
              id="firstName"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              required
              className="w-full"
            />
          </div>
          <div className="flex-1">
            <label
              htmlFor="lastName"
              className="mb-1 block text-sm font-medium text-gray-700"
            >
              Last name
            </label>
            <Input
              id="lastName"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              required
              className="w-full"
            />
          </div>
        </div>
        <div>
          <span className="mb-1 block text-sm font-medium text-gray-700">
            Date of birth
          </span>
          <DateInput
            initialDay={initialParts.day}
            initialMonth={initialParts.month}
            initialYear={initialParts.year}
            onChange={setDob}
          />
        </div>
        <div>
          <label
            htmlFor="ward"
            className="mb-1 block text-sm font-medium text-gray-700"
          >
            Ward
          </label>
          <Input
            id="ward"
            value={ward}
            onChange={(e) => setWard(e.target.value)}
            required
            className="w-full"
          />
        </div>
        <div>
          <label
            htmlFor="code"
            className="mb-1 block text-sm font-medium text-gray-700"
          >
            Participant code
          </label>
          <Input
            id="code"
            value={participantCode}
            onChange={(e) => setParticipantCode(e.target.value)}
            required
            className="w-full"
          />
        </div>
        {updatePatient.isError && (
          <p className="text-sm text-red-600">
            Could not save changes. The participant code may already be in use.
          </p>
        )}
        <Button type="submit" disabled={updatePatient.isPending || !dob}>
          {updatePatient.isPending ? 'Saving…' : 'Save changes'}
        </Button>
      </form>
    </div>
  )
}
