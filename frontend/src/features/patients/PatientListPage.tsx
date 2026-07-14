import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePatients } from '@/features/patients/api'
import { Input } from '@/shared/components/ui/Input'
import { fullName } from '@/shared/format'

export function PatientListPage() {
  const { data: patients, isLoading, isError } = usePatients()
  const navigate = useNavigate()

  const [search, setSearch] = useState('')

  const filtered = useMemo(() => {
    if (!patients) return []
    const q = search.trim().toLowerCase()
    return patients.filter((p) => fullName(p).toLowerCase().includes(q))
  }, [patients, search])

  return (
    <div>
      <h1 className="mb-4 text-xl font-bold text-gray-900 sm:text-2xl">
        Patients
      </h1>

      {/* Stacks on mobile; search + button side by side from sm upwards. */}
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <Input
          type="search"
          placeholder="Search by name..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full sm:flex-1"
        />
        <Link
          to="/patients/new"
          className="rounded-md bg-blue-600 px-8 py-2.5 text-center text-base font-medium text-white hover:bg-blue-700 sm:text-lg"
        >
          Add new patient
        </Link>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-300 bg-white">
        <table className="w-full text-left">
          <thead className="border-b border-gray-300 bg-gray-50 text-xs uppercase text-gray-500 sm:text-sm">
            <tr>
              <th className="px-4 py-4">Patient Name</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-300">
            {isLoading && (
              <tr>
                <td className="px-4 py-6 text-base text-gray-500">
                  Loading patients...
                </td>
              </tr>
            )}
            {isError && (
              <tr>
                <td className="px-4 py-6 text-base text-red-600">
                  Could not load patients.
                </td>
              </tr>
            )}
            {patients && filtered.length === 0 && (
              <tr>
                <td className="px-4 py-6 text-base text-gray-500">
                  No matching patients.
                </td>
              </tr>
            )}
            {filtered.map((patient) => (
              <tr
                key={patient.id}
                onClick={() => navigate(`/patients/${patient.id}`)}
                className="cursor-pointer hover:bg-gray-50"
              >
                <td className="px-4 py-5 text-base font-medium text-gray-900 sm:text-lg">
                  {fullName(patient)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
