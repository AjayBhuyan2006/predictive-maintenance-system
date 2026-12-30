import { useState } from 'react'
import { useAsync } from '../../hooks/useAsync'
import { machinePredictions } from '../../services/predictions'
import { listReadings } from '../../services/readings'
import type { Machine } from '../../types'
import { dateTime } from '../../utils/format'
import { SENSOR_FIELDS } from '../../utils/validation'
import { Async, Card, Pager, Table } from '../common/ui'
import { PredictionTable } from '../predictions/PredictionTable'

const LIMIT = 10

export function ReadingHistory({ id }: { id: number }) {
  const [offset, setOffset] = useState(0)
  const state = useAsync(() => listReadings(id, { limit: LIMIT, offset }), [id, offset])
  return (
    <Card title="Sensor readings">
      <Async state={state}>{(page) => (
        <>
          <Table empty="No readings yet." head={['Recorded', ...SENSOR_FIELDS.map((f) => `${f.label} (${f.unit})`)]}
            rows={page.items.map((r) => ({ key: r.id, cells: [dateTime(r.recorded_at), ...SENSOR_FIELDS.map((f) => Number(r[f.name].toFixed(2)))] }))} />
          <Pager {...page} onChange={setOffset} />
        </>
      )}</Async>
    </Card>
  )
}

export function MachinePredictions({ machine }: { machine: Machine }) {
  const [offset, setOffset] = useState(0)
  const state = useAsync(() => machinePredictions(machine.id, LIMIT, offset), [machine.id, offset])
  return (
    <Card title="Prediction history">
      <Async state={state}>{(page) => (
        <>
          <PredictionTable items={page.items} machines={[machine]} />
          <Pager {...page} onChange={setOffset} />
        </>
      )}</Async>
    </Card>
  )
}
