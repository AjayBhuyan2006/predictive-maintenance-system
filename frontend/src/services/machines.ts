import { get, getAll, http } from './http'
import type { Machine, MachineInput } from '../types'

export const listAllMachines = (includeRetired = false) =>
  getAll<Machine>('/machines', { include_deleted: includeRetired }).then((r) => r.items)
export const getMachine = (id: number) => get<Machine>(`/machines/${id}`)
export const createMachine = (body: MachineInput) => http.post<Machine>('/machines', body).then((r) => r.data)
export const updateMachine = (id: number, body: MachineInput) => http.put<Machine>(`/machines/${id}`, body).then((r) => r.data)
/** Soft delete: the backend keeps the history. */
export const retireMachine = (id: number) => http.delete(`/machines/${id}`)
