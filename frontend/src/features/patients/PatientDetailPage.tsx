import { useParams } from 'react-router-dom'

export function PatientDetailPage() {
  const { patientId } = useParams()
  return <h1>Patient {patientId}</h1>
}
