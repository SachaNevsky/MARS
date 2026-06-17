export interface User {
  id: string
  role: string
  name: string
  email: string
  created_at: string
}

export interface Patient {
  id: string
  first_name: string
  last_name: string
  date_of_birth: string
  ward: string
  participant_code: string
  created_at: string
  updated_at: string
}

export interface Visit {
  id: string
  patient_id: string
  clinician_id: string
  date: string
  notes: string
  created_at: string
  updated_at: string
}

export type AnalysisStatus = 'queued' | 'processing' | 'complete' | 'failed'

export interface Analysis {
  id: string
  visit_id: string
  status: AnalysisStatus
  error_message: string | null
  created_at: string
  completed_at: string | null
}

export interface KinematicSeries {
  label: string // e.g. "Shoulder Elevation"
  unit: string // e.g. "degrees", "deg/s"
  time: number[] // timestamps, seconds
  values: number[] // measurement per timestamp
}

export interface Kinematics {
  series: KinematicSeries[]
}

export interface Result {
  id: string
  analysis_id: string
  kinematics: Kinematics
}
