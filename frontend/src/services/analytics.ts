// The API has no analytics endpoint: these figures are calculated from its real list endpoints.
import { listAlerts } from './alerts'
import { listAllMachines } from './machines'
import { allPredictions, machinePredictions } from './predictions'
import type { Machine, Prediction } from '../types'

export type Health = 'Healthy' | 'At risk' | 'Not assessed'

export function healthOf(latest?: Prediction): Health {
  if (!latest) return 'Not assessed'
  return latest.predicted_failure || latest.risk_level === 'HIGH' || latest.risk_level === 'CRITICAL' ? 'At risk' : 'Healthy'
}

async function latestPerMachine(machines: Machine[]) {
  const latest = new Map<number, Prediction>()
  for (let i = 0; i < machines.length; i += 6) {   // at most six requests at once
    await Promise.all(machines.slice(i, i + 6).map(async (m) => {
      const page = await machinePredictions(m.id, 1)
      if (page.items[0]) latest.set(m.id, page.items[0])
    }))
  }
  return latest
}

export async function loadDashboard() {
  const [machines, predictions, open, acknowledged] = await Promise.all([
    listAllMachines(), allPredictions(), listAlerts({ status: 'open', limit: 1 }), listAlerts({ status: 'acknowledged', limit: 1 }),
  ])
  return { machines, predictions, latest: await latestPerMachine(machines), openAlerts: open.total, acknowledgedAlerts: acknowledged.total }
}
