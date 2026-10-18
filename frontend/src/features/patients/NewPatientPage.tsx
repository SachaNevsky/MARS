import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCreatePatient } from '@/features/patients/api'
import { Button } from '@/shared/components/ui/Button'
import { DateInput } from '@/shared/components/ui/DateInput'
import { Input } from '@/shared/components/ui/Input'
import { SideInput } from '@/shared/components/ui/SideInput'
import { IconAddPatient, IconBack } from '@/shared/components/ui/icons'
import type { Side } from '@/types/models'

export function NewPatientPage() {
  const navigate = useNavigate()
  const createPatient = useCreatePatient()

  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [dob, setDob] = useState<string | null>(null)
  const [participantCode, setParticipantCode] = useState('')
  const [affectedSide, setAffectedSide] = useState<Side | null>(null)
  const [dominantHand, setDominantHand] = useState<Side | null>(null)

  const handleSubmit = (e: SyntheticEvent) => {
    e.preventDefault()
    if (!dob) return // date invalid; DateInput already shows the error
    createPatient.mutate(
      {
        first_name: firstName,
        last_name: lastName,
        date_of_birth: dob,
        participant_code: participantCode,
        affected_side: affectedSide,
        dominant_hand: dominantHand,
      },
      {
        onSuccess: (patient) => navigate(`/patients/${patient.id}`),
      },
    )
  }

  const labelClass = 'mb-1 block text-base font-medium text-gray-700 sm:text-lg'

  return (
    <div className="max-w-md">
      <p>
        <Link
          to="/"
          className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
        >
          <IconBack />
          All patients
        </Link>
      </p>
      <h1 className="mb-4 mt-2 text-xl font-bold text-gray-900 sm:text-2xl">
        New patient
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
          <DateInput onChange={setDob} />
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
        {createPatient.isError && (
          <p className="text-base text-red-600">
            Could not create patient. The participant code may already be in
            use.
          </p>
        )}
        <Button
          type="submit"
          variant="secondary"
          icon={<IconAddPatient />}
          disabled={createPatient.isPending || !dob}
        >
          {createPatient.isPending ? 'Creating...' : 'Create patient'}
        </Button>
      </form>
    </div>
  )
}
