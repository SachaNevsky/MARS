import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePatients } from '@/features/patients/api'
import { StatusBadge } from '@/shared/components/StatusBadge'
import { Input } from '@/shared/components/ui/Input'
import { calculateAge } from '@/shared/format'

// TEMP fields not yet in the schema.
function patientWard(): string {
  return 'TEMP'
}
function patientStatus(): 'TEMP' {
  return 'TEMP'
}

export function PatientListPage() {
  const { data: patients, isLoading, isError } = usePatients()
  const navigate = useNavigate()

  const [search, setSearch] = useState('')
  const [wardFilter, setWardFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')

  const wardOptions = useMemo(() => {
    if (!patients) return []
    return Array.from(new Set(patients.map(() => patientWard()))).sort()
  }, [patients])

  const statusOptions = useMemo(() => {
    if (!patients) return []
    return Array.from(new Set(patients.map(() => patientStatus()))).sort()
  }, [patients])

  const filtered = useMemo(() => {
    if (!patients) return []
    return patients.filter((p) => {
      const matchesSearch = p.name
        .toLowerCase()
        .includes(search.trim().toLowerCase())
      const matchesWard = wardFilter === 'all' || patientWard() === wardFilter
      const matchesStatus =
        statusFilter === 'all' || patientStatus() === statusFilter
      return matchesSearch && matchesWard && matchesStatus
    })
  }, [patients, search, wardFilter, statusFilter])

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
        <select
          value={wardFilter}
          onChange={(e) => setWardFilter(e.target.value)}
          className="rounded-md border border-gray-800 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-1 focus:ring-blue-600"
        >
          <option value="all">All wards</option>
          {wardOptions.map((w) => (
            <option key={w} value={w}>
              {w}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border border-gray-800 px-3 py-2 text-sm outline-none focus:border-blue-600 focus:ring-1 focus:ring-blue-600"
        >
          <option value="all">All statuses</option>
          {statusOptions.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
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
              <th className="px-4 py-3">Ward</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Last Session</th>
              <th className="px-4 py-3">Alerts</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-gray-500">
                  Loading patients…
                </td>
              </tr>
            )}
            {isError && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-red-600">
                  Could not load patients.
                </td>
              </tr>
            )}
            {patients && filtered.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-gray-500">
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
                  <td className="px-4 py-3">
                    <span className="font-medium text-gray-900">
                      {patient.name}
                    </span>
                    <div className="text-xs text-gray-500">
                      {age !== null ? `${age} years` : '—'}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-gray-700">{patientWard()}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={patientStatus()} />
                  </td>
                  <td className="px-4 py-3 text-gray-700">TEMP</td>
                  <td className="px-4 py-3 text-gray-700">TEMP</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
