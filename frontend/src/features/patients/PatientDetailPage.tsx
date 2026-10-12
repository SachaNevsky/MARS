// frontend/src/features/patients/PatientDetailPage.tsx

import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient } from '@/features/patients/api'
import { useVisits } from '@/features/visits/api'
import { Button } from '@/shared/components/ui/Button'
import {
	IconAssessment,
	IconBack,
	IconChevron,
	IconEdit,
	IconExport,
	IconPatient,
} from '@/shared/components/ui/icons'
import { calculateAge, formatDate, fullName } from '@/shared/format'
import type { Patient } from '@/types/models'
import { ProgressCharts } from './ProgressCharts'
import { StickyBanner, useScrolledPast } from '@/shared/components/StickyBanner'

export function PatientDetailPage() {
	const { patientId } = useParams()
	if (!patientId) return <p>Missing patient id.</p>
	return <PatientDetail patientId={patientId} />
}

function PatientDetail({ patientId }: { patientId: string }) {
	const patientQuery = usePatient(patientId)

	if (patientQuery.isLoading) {
		return <p className="text-base text-gray-500">Loading...</p>
	}
	if (patientQuery.isError || !patientQuery.data) {
		return <p className="text-base text-red-600">Could not load patient.</p>
	}
	return <PatientDetailView patient={patientQuery.data} />
}

function PatientDetailView({ patient }: { patient: Patient }) {
	const navigate = useNavigate()
	const visitsQuery = useVisits(patient.id)
	const { markerRef, past } = useScrolledPast()

	const age = calculateAge(patient.date_of_birth)
	const visits = visitsQuery.data ?? []

	return (
		<>
			<StickyBanner visible={past} tone="pink">
				{fullName(patient)}
			</StickyBanner>
			<div className="space-y-6">
				<p>
					<Link
						to="/"
						className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
					>
						<IconBack />
						All patients
					</Link>
				</p>

				<div className="flex items-start gap-4">
					<div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gray-200 text-gray-600 sm:h-14 sm:w-14">
						<IconPatient size={24} />
					</div>
					<div className="min-w-0 flex-1">
						<h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
							{fullName(patient)}
						</h1>
						<div ref={markerRef} />
						<p className="text-base text-gray-500">
							{age !== null ? `${age} years` : '-'} · DOB{' '}
							{formatDate(patient.date_of_birth)}
						</p>
						<div className="mt-2 flex flex-wrap gap-2">
							<Link to={`/patients/${patient.id}/edit`}>
								<Button icon={<IconEdit />}>Edit details</Button>
							</Link>
							<div className="sm:hidden">
								<Button
									variant="secondary"
									icon={<IconExport />}
									onClick={() => navigate(`/patients/${patient.id}/export`)}
								>
									Export patient data
								</Button>
							</div>
						</div>
					</div>
					<div className="hidden shrink-0 sm:block">
						<Button
							variant="primary"
							icon={<IconExport />}
							onClick={() => navigate(`/patients/${patient.id}/export`)}
						>
							Export patient data
						</Button>
					</div>
				</div>

				<section className="rounded-lg border border-gray-200 bg-white p-4">
					<h2 className="mb-2 text-base font-semibold text-gray-700 sm:text-lg">
						Results over time
					</h2>
					<ProgressCharts patientId={patient.id} />
				</section>

				<Button
					onClick={() => navigate(`/patients/${patient.id}/assessment/new`)}
					className="w-full py-4"
					icon={<IconAssessment size={20} />}
				>
					Start New Arm Movement Assessment
				</Button>

				<section>
					<h2 className="mb-3 text-lg font-semibold text-gray-900 sm:text-xl">
						Previous visits
					</h2>

					{visitsQuery.isLoading && (
						<p className="text-base text-gray-500">Loading...</p>
					)}
					{visits.length === 0 && !visitsQuery.isLoading && (
						<p className="rounded-lg border border-dashed border-gray-300 p-4 text-base text-gray-500">
							No visits yet.
						</p>
					)}
					{visits.length > 0 && (
						<ul className="space-y-3">
							{visits.map((visit) => (
								<li key={visit.id}>
									<Link
										to={`/patients/${patient.id}/visits/${visit.id}`}
										className="group flex items-center justify-between rounded-lg border border-gray-200 bg-white px-4 py-4 hover:border-blue-400 hover:bg-blue-50"
									>
										<span className="flex items-center gap-3 text-base font-medium text-gray-900 sm:text-lg">
											<span className="text-gray-400 group-hover:text-blue-600">
												<IconAssessment />
											</span>
											{formatDate(visit.date)}
										</span>
										<span className="text-gray-400 group-hover:text-blue-600">
											<IconChevron />
										</span>
									</Link>
								</li>
							))}
						</ul>
					)}
				</section>
			</div>
		</>
	)
}
