import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePatients } from '@/features/patients/api'
import { Input } from '@/shared/components/ui/Input'
import { calculateAge, fullName } from '@/shared/format'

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
      <h1 className="mb-4 text-2xl font-bold text-gray-900">Patients</h1>

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Input
          type="search"
          placeholder="Search by name…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="min-w-50 flex-1"
        />
        <Link
          to="/patients/new"
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Add new patient
        </Link>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-gray-200 bg-gray-50 text-xs uppercase text-gray-500">
            <tr>
              <th className="px-4 py-3">Patient Name</th>
              <th className="px-4 py-3">Age</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading && (
              <tr>
                <td colSpan={2} className="px-4 py-6 text-gray-500">
                  Loading patients…
                </td>
              </tr>
            )}
            {isError && (
              <tr>
                <td colSpan={2} className="px-4 py-6 text-red-600">
                  Could not load patients.
                </td>
              </tr>
            )}
            {patients && filtered.length === 0 && (
              <tr>
                <td colSpan={2} className="px-4 py-6 text-gray-500">
                  No matching patients.
                </td>
              </tr>
            )}
            {filtered.map((patient) => {
              const age = calculateAge(patient.date_of_birth)
              return (
                <tr
                  key={patient.id}
                  onClick={() => navigate(`/patients/${patient.id}`)}
                  className="cursor-pointer hover:bg-gray-50"
                >
                  <td className="px-4 py-3 font-medium text-gray-900">
                    {fullName(patient)}
                  </td>
                  <td className="px-4 py-3 text-gray-700">
                    {age !== null ? `${age} years` : '-'}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
