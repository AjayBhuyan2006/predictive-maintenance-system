import { get, http } from './http'
import type { Alert, AlertStatus, Page } from '../types'

export const listAlerts = (params: { status?: string; severity?: string; machine_id?: string; limit?: number; offset?: number }) =>
  get<Page<Alert>>('/alerts', params)
export const setAlertStatus = (id: number, status: Exclude<AlertStatus, 'open'>) =>
  http.patch<Alert>(`/alerts/${id}/status`, { status }).then((r) => r.data)
