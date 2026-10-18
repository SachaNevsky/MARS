import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient, useUpdatePatient } from '@/features/patients/api'
import { Button } from '@/shared/components/ui/Button'
import { DateInput } from '@/shared/components/ui/DateInput'
import { Input } from '@/shared/components/ui/Input'
import { SideInput } from '@/shared/components/ui/SideInput'
import { IconBack, IconSave } from '@/shared/components/ui/icons'
import { isoToDateParts } from '@/shared/format'
import type { Patient, Side } from '@/types/models'

export function EditPatientPage() {
  const { patientId } = useParams()
  if (!patientId) return <p>Missing patient id.</p>
  return <EditPatientLoader patientId={patientId} />
}

function EditPatientLoader({ patientId }: { patientId: string }) {
  const patientQuery = usePatient(patientId)

  if (patientQuery.isLoading) {
    return <p className="text-base text-gray-500">Loading...</p>
  }
  if (patientQuery.isError || !patientQuery.data) {
    return <p className="text-base text-red-600">Could not load patient.</p>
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
  const [participantCode, setParticipantCode] = useState(
    patient.participant_code,
  )
  const [affectedSide, setAffectedSide] = useState<Side | null>(
    patient.affected_side,
  )
  const [dominantHand, setDominantHand] = useState<Side | null>(
    patient.dominant_hand,
  )

  const handleSubmit = (e: SyntheticEvent) => {
    e.preventDefault()
    if (!dob) return
    updatePatient.mutate(
      {
        first_name: firstName,
        last_name: lastName,
        date_of_birth: dob,
        participant_code: participantCode,
        affected_side: affectedSide,
        dominant_hand: dominantHand,
      },
      {
        onSuccess: () => navigate(`/patients/${patient.id}`),
      },
    )
  }

  const labelClass = 'mb-1 block text-base font-medium text-gray-700 sm:text-lg'

  return (
    <div className="max-w-md">
      <p>
        <Link
          to={`/patients/${patient.id}`}
          className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
        >
          <IconBack />
          Back to patient
        </Link>
      </p>
      <h1 className="mb-4 mt-2 text-xl font-bold text-gray-900 sm:text-2xl">
        Edit patient
      </h1>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="flex-1">
            <label htmlFor="firstName" className={labelClass}>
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
            <label htmlFor="lastName" className={labelClass}>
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
          <span className={labelClass}>Date of birth</span>
          <DateInput
            initialDay={initialParts.day}
            initialMonth={initialParts.month}
            initialYear={initialParts.year}
            onChange={setDob}
          />
        </div>
        <div>
          <label htmlFor="code" className={labelClass}>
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
        <SideInput
          name="affectedSide"
          legend="Affected side"
          value={affectedSide}
          onChange={setAffectedSide}
        />
        <SideInput
          name="dominantHand"
          legend="Dominant hand"
          value={dominantHand}
          onChange={setDominantHand}
        />
        {updatePatient.isError && (
          <p className="text-base text-red-600">
            Could not save changes. The participant code may already be in use.
          </p>
        )}
        <Button
          type="submit"
          variant="secondary"
          icon={<IconSave />}
          disabled={updatePatient.isPending || !dob}
        >
          {updatePatient.isPending ? 'Saving...' : 'Save changes'}
        </Button>
      </form>
    </div>
  )
}
