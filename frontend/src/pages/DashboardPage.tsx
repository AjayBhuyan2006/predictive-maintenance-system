import { AlertTriangle, Bell, CheckCircle2, Cpu } from 'lucide-react'
import { AreaCard, BarCard, PieCard } from '../components/charts/Charts'
import { MachineSensorTrends } from '../components/charts/MachineSensorTrends'
import { Async, Card, PageHeader, Truncated } from '../components/common/ui'
import { StatCard } from '../components/dashboard/StatCard'
import { PredictionTable } from '../components/predictions/PredictionTable'
import { useAsync } from '../hooks/useAsync'
import { healthOf, loadDashboard } from '../services/analytics'
import { outcomeCounts, perDay, riskCounts } from '../utils/format'

export function DashboardPage() {
  const state = useAsync(loadDashboard, [])
  return (
    <>
      <PageHeader title="Dashboard" note="Healthy and at risk use each machine's most recent prediction (at risk: failure alert, HIGH or CRITICAL)." />
      <Async state={state}>{(d) => {
        const health = (['Healthy', 'At risk', 'Not assessed'] as const).map((name) => ({ name, value: d.machines.filter((m) => healthOf(d.latest.get(m.id)) === name).length }))
        return (
          <div className="space-y-4">
            <Truncated total={d.predictions.total} />
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Registered machines" value={d.machines.length} icon={Cpu} to="/machines" />
              <StatCard label="Healthy machines" value={health[0].value} hint={`${health[2].value} not assessed`} icon={CheckCircle2} to="/machines" />
              <StatCard label="High-risk machines" value={health[1].value} icon={AlertTriangle} to="/machines" />
              <StatCard label="Open alerts" value={d.openAlerts} hint={`${d.acknowledgedAlerts} acknowledged`} icon={Bell} to="/alerts" />
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <PieCard title="Machine health" data={health} />
              <BarCard title="Machine status distribution" x="name" data={['active', 'maintenance', 'inactive'].map((name) => ({ name, value: d.machines.filter((m) => m.status === name).length }))} />
              <BarCard title="Risk distribution (all predictions)" data={riskCounts(d.predictions.items)} x="name" />
              <PieCard title="Failure prediction statistics" data={outcomeCounts(d.predictions.items)} />
            </div>
            <AreaCard title="Predictions per day" data={perDay(d.predictions.items)} x="day" series={[{ key: 'predictions', label: 'All', color: '#1d4ed8' }, { key: 'failures', label: 'Failure alerts', color: '#dc2626' }]} />
            <MachineSensorTrends machines={d.machines} />
            <Card title="Recent predictions"><PredictionTable items={d.predictions.items.slice(0, 8)} machines={d.machines} /></Card>
          </div>
        )
      }}</Async>
    </>
  )
}
