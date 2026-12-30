import { get, getAll, http } from './http'
import type { Explanation, Page, Prediction, Reading } from '../types'

export interface PredictionFilters { machine_id?: number; risk_level?: string; from?: string; to?: string }
export const listPredictions = (params: PredictionFilters & { limit?: number; offset?: number }) =>
  get<Page<Prediction>>('/predictions', params)
export const allPredictions = (params: PredictionFilters = {}) => getAll<Prediction>('/predictions', params)
export const machinePredictions = (id: number, limit = 100, offset = 0) =>
  get<Page<Prediction>>(`/machines/${id}/predictions`, { limit, offset })
/** Explains the same inputs the stored prediction used. The explanation itself is not stored. */
export const explainPrediction = (r: Reading, objective: string) =>
  http.post<Explanation>('/predictions/explain', {
    type: r.machine_type, air_temperature_k: r.air_temperature_k, process_temperature_k: r.process_temperature_k,
    rotational_speed_rpm: r.rotational_speed_rpm, torque_nm: r.torque_nm, tool_wear_min: r.tool_wear_min, objective, top_n: 5,
  }).then((res) => res.data)
