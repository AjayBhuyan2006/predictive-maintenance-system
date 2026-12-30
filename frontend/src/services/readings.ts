import { get, http } from './http'
import type { Page, Reading, ReadingResult, SensorValues } from '../types'

export const listReadings = (machineId: number, params: object = {}) =>
  get<Page<Reading>>(`/machines/${machineId}/readings`, params)
/** Stores the reading; the backend predicts and raises alerts. */
export const submitReading = (machineId: number, body: SensorValues) =>
  http.post<ReadingResult>(`/machines/${machineId}/readings`, body).then((r) => r.data)
