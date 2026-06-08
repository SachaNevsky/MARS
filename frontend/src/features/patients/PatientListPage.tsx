import { Link } from 'react-router-dom'
import { usePatients } from '@/features/patients/api'

export function PatientListPage() {
  const { data: patients, isLoading, isError } = usePatients()

  return (
    <div>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <h1>Patients</h1>
        <Link to="/patients/new">
          <button>New patient</button>
        </Link>
      </div>

      {isLoading && <p>Loading patients…</p>}
      {isError && (
        <p style={{ color: 'crimson' }}>Could not load patients.</p>
      )}
      {patients && patients.length === 0 && <p>No patients yet.</p>}
      {patients && patients.length > 0 && (
        <ul>
          {patients.map((patient) => (
            <li key={patient.id}>
              <Link to={`/patients/${patient.id}`}>
                {patient.name} ({patient.participant_code})
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
