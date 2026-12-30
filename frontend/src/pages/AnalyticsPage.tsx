import { useState } from 'react'
import { AreaCard, BarCard, PieCard } from '../components/charts/Charts'
import { MachineSensorTrends } from '../components/charts/MachineSensorTrends'
import { Async, Field, PageHeader, Truncated } from '../components/common/ui'
import { useAsync } from '../hooks/useAsync'
import { listAllMachines } from '../services/machines'
import { allPredictions } from '../services/predictions'
import type { Machine, Prediction } from '../types'
import { dayRange, outcomeCounts, perDay, riskCounts } from '../utils/format'

function compare(machines: Machine[], items: Prediction[]) {
  return machines.map((m) => {
    const own = items.filter((p) => p.machine_id === m.id)
    return { code: m.machine_code, predictions: own.length, failures: own.filter((p) => p.predicted_failure).length,
      average: own.length ? Number((own.reduce((s, p) => s + p.failure_probability, 0) / own.length).toFixed(4)) : 0 }
  }).filter((r) => r.predictions).sort((a, b) => b.average - a.average).slice(0, 12)
}

export function AnalyticsPage() {
  const [range, setRange] = useState({ from: '', to: '' })
  const invalid = range.from && range.to && range.from > range.to
  const state = useAsync(() => Promise.all([allPredictions(invalid ? {} : dayRange(range.from, range.to)), listAllMachines()]), [range.from, range.to])
  return (
    <>
      <PageHeader title="Analytics" note="Calculated from stored predictions and readings.">
        <div className="flex gap-2">
          <Field label="From"><input type="date" className="input" value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} /></Field>
          <Field label="To" error={invalid ? 'Before “From”; ignored.' : undefined}><input type="date" className="input" value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} /></Field>
        </div>
      </PageHeader>
      <Async state={state}>{([predictions, machines]) => (
        <div className="space-y-4">
          <Truncated total={predictions.total} />
          <div className="grid gap-4 lg:grid-cols-2">
            <PieCard title="Failure distribution" data={outcomeCounts(predictions.items)} />
            <BarCard title="Risk distribution" data={riskCounts(predictions.items)} x="name" />
          </div>
          <AreaCard title="Prediction trend (per day)" data={perDay(predictions.items)} x="day" series={[{ key: 'predictions', label: 'All', color: '#1d4ed8' }, { key: 'failures', label: 'Failure alerts', color: '#dc2626' }]} />
          <div className="grid gap-4 lg:grid-cols-2">
            <BarCard title="Machine comparison: predictions" data={compare(machines, predictions.items)} x="code" series={[{ key: 'predictions', label: 'All', color: '#1d4ed8' }, { key: 'failures', label: 'Failure alerts', color: '#dc2626' }]} />
            <BarCard title="Machine comparison: average model score" data={compare(machines, predictions.items)} x="code" series={[{ key: 'average', label: 'Average score', color: '#7c3aed' }]} />
          </div>
          <MachineSensorTrends machines={machines} />
        </div>
      )}</Async>
    </>
  )
}
