import { useParams } from 'react-router-dom'

export function VisitPage() {
  const { visitId } = useParams()
  return <h1>Visit {visitId}</h1>
}
