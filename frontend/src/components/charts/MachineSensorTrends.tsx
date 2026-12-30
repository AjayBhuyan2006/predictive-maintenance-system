import { useState } from 'react'
import { useAsync } from '../../hooks/useAsync'
import { listReadings } from '../../services/readings'
import type { Machine } from '../../types'
import { Async, Card, Empty, Field } from '../common/ui'
import { SensorTrends } from './SensorTrends'

export function MachineSensorTrends({ machines }: { machines: Machine[] }) {
  const [id, setId] = useState(machines[0]?.id)
  const state = useAsync(() => (id ? listReadings(id, { limit: 100 }) : Promise.resolve(null)), [id])
  if (!machines.length) return <Card title="Sensor trends"><Empty message="No machines yet." /></Card>
  return (
    <>
      <div className="max-w-xs"><Field label="Sensor trends for (newest 100 readings)">
        <select className="input" value={id} onChange={(e) => setId(Number(e.target.value))}>{machines.map((m) => <option key={m.id} value={m.id}>{m.machine_code} · {m.machine_name}</option>)}</select>
      </Field></div>
      <Async state={state}>{(page) => <SensorTrends readings={page?.items ?? []} />}</Async>
    </>
  )
}
