// Mirrors the backend response schemas (src/api/schemas).
export type MachineType = 'L' | 'M' | 'H'
export type MachineStatus = 'active' | 'maintenance' | 'inactive' | 'retired'
export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
export type AlertStatus = 'open' | 'acknowledged' | 'resolved'
export const RISK_LEVELS: RiskLevel[] = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']

export interface Page<T> { items: T[]; total: number; limit: number; offset: number }
export interface MachineInput {
  machine_code: string; machine_name: string; machine_type: MachineType
  location: string | null; status: Exclude<MachineStatus, 'retired'>; installation_date: string | null
}
export interface Machine extends Omit<MachineInput, 'status'> {
  id: number; status: MachineStatus; created_at: string; updated_at: string; deleted_at: string | null
}
export interface SensorValues {
  air_temperature_k: number; process_temperature_k: number; rotational_speed_rpm: number
  torque_nm: number; tool_wear_min: number
}
export interface Reading extends SensorValues {
  id: number; machine_id: number; machine_type: MachineType; recorded_at: string; created_at: string
}
export interface Prediction {
  prediction_id: string; machine_id: number | null; sensor_reading_id: number | null; created_at: string
  predicted_failure: 0 | 1; failure_probability: number; risk_level: RiskLevel
  model_version: string; objective: string; alert_threshold: number; warnings: string[]
}
export interface Alert {
  id: number; machine_id: number; prediction_id: string; alert_type: string; severity: RiskLevel
  message: string; status: AlertStatus; occurrence_count: number; created_at: string
  last_seen_at: string; resolved_at: string | null
}
export interface ReadingResult { reading: Reading; prediction: Prediction; alert: Alert | null }
export interface Health { status: 'ok' | 'unavailable'; model_loaded: boolean; database_connected: boolean }
export interface Explanation {
  failure_probability: number; model_version: string; base_value: number; other_features_total: number; note: string
  top_features: { feature: string; value: number; contribution: number; direction: string; engineered_from: string | null }[]
}
