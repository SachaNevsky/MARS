export interface User {
  id: number
  role: string
  name: string
  email: string
  created_at: string
}

export interface Patient {
  id: number
  name: string
  date_of_birth: string
  participant_code: string
  created_at: string
}

export interface Visit {
  id: number
  patient_id: number
  clinician_id: number
  date: string
  notes: string
  created_at: string
}

export type AnalysisStatus = 'queued' | 'processing' | 'complete' | 'failed'

export interface Analysis {
  id: number
  visit_id: number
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
  id: number
  analysis_id: number
  kinematics: Kinematics
}
