import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCreatePatient } from '@/features/patients/api'
import { Button } from '@/shared/components/ui/Button'
import { DateInput } from '@/shared/components/ui/DateInput'
import { Input } from '@/shared/components/ui/Input'

export function NewPatientPage() {
  const navigate = useNavigate()
  const createPatient = useCreatePatient()

  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [dob, setDob] = useState<string | null>(null) // ISO or null when invalid
  const [ward, setWard] = useState('')
  const [participantCode, setParticipantCode] = useState('')

  const handleSubmit = (e: SyntheticEvent) => {
    e.preventDefault()
    if (!dob) return // date invalid; DateInput already shows the error
    createPatient.mutate(
      {
        first_name: firstName,
        last_name: lastName,
        date_of_birth: dob,
        ward,
        participant_code: participantCode,
      },
      {
        onSuccess: (patient) => navigate(`/patients/${patient.id}`),
      },
    )
  }

  return (
    <div className="max-w-md">
      <p>
        <Link to="/" className="text-sm text-blue-700 hover:underline">
          ← All patients
        </Link>
      </p>
      <h1 className="mb-4 mt-2 text-2xl font-bold text-gray-900">
        New patient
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
          <DateInput onChange={setDob} />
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
        {createPatient.isError && (
          <p className="text-sm text-red-600">
            Could not create patient. The participant code may already be in
            use.
          </p>
        )}
        <Button type="submit" disabled={createPatient.isPending || !dob}>
          {createPatient.isPending ? 'Creating…' : 'Create patient'}
        </Button>
      </form>
    </div>
  )
}
