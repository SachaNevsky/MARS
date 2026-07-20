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
  ward: string | null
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

// One phase-normalised row from the pipeline (101 per analysis).
// Keys match the pipeline's JSON exactly (spaces/hyphens included), so
// access is bracket-style: row['shoulder elevation'].
export interface KinematicsRow {
  phase_0to1: number
  phase_pct: number
  'shoulder elevation': number
  'shoulder plane of elevation': number
  'shoulder flex sagittal proj': number
  'shoulder abd frontal proj': number
  'shoulder rot transverse proj': number
  'elbow flex-ext': number
  'trunk displacement norm': number
  'elbow velocity norm': number
  'wrist velocity norm': number
}

export interface Result {
  kinematics_json: KinematicsRow[]
}

export interface Analysis {
  id: string
  visit_id: string
  action: string
  hand: string
  number: number
  keep_video: boolean
  status: AnalysisStatus
  error_message: string | null
  created_at: string
  completed_at: string | null
  result: Result | null
}
