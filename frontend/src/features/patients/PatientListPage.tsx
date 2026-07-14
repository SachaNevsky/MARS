import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePatients } from '@/features/patients/api'
import { Input } from '@/shared/components/ui/Input'
import {
  IconAddPatient,
  IconChevron,
  IconPatient,
  IconSearch,
} from '@/shared/components/ui/icons'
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

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative w-full sm:flex-1">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gray-400">
            <IconSearch />
          </span>
          <Input
            type="search"
            placeholder="Search by name..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10"
          />
        </div>
        <Link
          to="/patients/new"
          className="inline-flex items-center justify-center gap-2 rounded-md bg-blue-600 px-8 py-2.5 text-base font-medium text-white hover:bg-blue-700 sm:text-lg"
        >
          <IconAddPatient />
          Add new patient
        </Link>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-300 bg-white">
        <table className="w-full text-left">
          <thead className="border-b border-gray-300 bg-gray-50 text-xs uppercase text-gray-500 sm:text-sm">
            <tr>
              <th className="px-4 py-4">Patient Name</th>
              <th className="px-4 py-4" aria-label="Open" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-300">
            {isLoading && (
              <tr>
                <td colSpan={2} className="px-4 py-6 text-base text-gray-500">
                  Loading patients...
                </td>
              </tr>
            )}
            {isError && (
              <tr>
                <td colSpan={2} className="px-4 py-6 text-base text-red-600">
                  Could not load patients.
                </td>
              </tr>
            )}
            {patients && filtered.length === 0 && (
              <tr>
                <td colSpan={2} className="px-4 py-6 text-base text-gray-500">
                  No matching patients.
                </td>
              </tr>
            )}
            {filtered.map((patient) => (
              <tr
                key={patient.id}
                onClick={() => navigate(`/patients/${patient.id}`)}
                className="group cursor-pointer hover:bg-gray-50"
              >
                <td className="px-4 py-5">
                  <span className="flex items-center gap-3 text-base font-medium text-gray-900 sm:text-lg">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gray-200 text-gray-600">
                      <IconPatient />
                    </span>
                    {fullName(patient)}
                  </span>
                </td>
                <td className="px-4 py-5 text-right text-gray-400 group-hover:text-gray-600">
                  <span className="inline-flex">
                    <IconChevron />
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
