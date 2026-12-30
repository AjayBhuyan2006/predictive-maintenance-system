import { RISK_LEVELS, type Machine, type Prediction } from '../types'

export const dateTime = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
export const score = (p: number) => p.toFixed(4)

export const machineLabel = (machines: Machine[], id: number | null) => {
  if (id === null) return 'Ad hoc (no machine)'
  const m = machines.find((x) => x.id === id)
  return m ? `${m.machine_code} · ${m.machine_name}` : `Machine #${id}`
}

/** Turns <input type="date"> values into the whole local day, with a time zone, as the API requires. */
export const dayRange = (from: string, to: string) => ({
  from: from ? new Date(`${from}T00:00:00`).toISOString() : undefined,
  to: to ? new Date(`${to}T23:59:59.999`).toISOString() : undefined,
})

export const riskCounts = (items: Prediction[]) =>
  RISK_LEVELS.map((name) => ({ name, value: items.filter((p) => p.risk_level === name).length }))

export const outcomeCounts = (items: Prediction[]) => [
  { name: 'No alert', value: items.filter((p) => !p.predicted_failure).length },
  { name: 'Failure alert', value: items.filter((p) => p.predicted_failure).length },
]

export function perDay(items: Prediction[]) {
  const days = new Map<string, { day: string; predictions: number; failures: number }>()
  for (const p of [...items].sort((a, b) => a.created_at.localeCompare(b.created_at))) {
    const day = new Date(p.created_at).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: '2-digit' })
    const row = days.get(day) ?? { day, predictions: 0, failures: 0 }
    row.predictions += 1
    row.failures += p.predicted_failure
    days.set(day, row)
  }
  return [...days.values()]
}
