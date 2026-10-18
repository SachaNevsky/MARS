// frontend/src/types/models.ts

export interface User {
  id: string
  role: string
  name: string
  email: string
  created_at: string
}

export type Side = 'left' | 'right'

export interface Patient {
  id: string
  first_name: string
  last_name: string
  date_of_birth: string
  ward: string | null
  participant_code: string
  affected_side: Side | null
  dominant_hand: Side | null
  created_at: string
  updated_at: string
}

export interface Visit {
  id: string
  patient_id: string
  clinician_id: string
  clinician_name: string
  date: string
  notes: string
  created_at: string
  updated_at: string
}

export type AnalysisStatus = 'queued' | 'processing' | 'complete' | 'failed'
export type AnalysisPhase = 'pre' | 'post'
export type KinematicsRow = Record<string, number | null>
export type AnalysisSummary = Record<string, number | null>

export interface Result {
  kinematics_json: KinematicsRow[]
  summary_json: AnalysisSummary | null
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
  phase: AnalysisPhase | null
  tags: string[]
  notes: string
  result: Result | null
}
