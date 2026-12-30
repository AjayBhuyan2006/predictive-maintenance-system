import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { SensorTrends } from '../components/charts/SensorTrends'
import { ConfirmDialog } from '../components/common/Dialog'
import { Async, Badge, Card, PageHeader } from '../components/common/ui'
import { MachineForm } from '../components/machines/MachineForm'
import { MachinePredictions, ReadingHistory } from '../components/machines/MachineHistory'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../hooks/useToast'
import { healthOf } from '../services/analytics'
import { toApiError } from '../services/http'
import { getMachine, retireMachine } from '../services/machines'
import { machinePredictions } from '../services/predictions'
import { listReadings } from '../services/readings'
import { dateTime } from '../utils/format'

export function MachineDetailsPage() {
  const id = Number(useParams().id)
  const valid = Number.isInteger(id) && id > 0
  const state = useAsync(
    () => (valid ? Promise.all([getMachine(id), listReadings(id, { limit: 100 }), machinePredictions(id, 1)]) : Promise.resolve(null)), [id])
  const [dialog, setDialog] = useState<'edit' | 'retire'>()
  const [busy, setBusy] = useState(false)
  const notify = useToast()
  const navigate = useNavigate()
  if (!valid) return <Card>Machine not found. <Link className="underline" to="/machines">Back to machines</Link></Card>

  async function retire() {
    setBusy(true)
    try {
      await retireMachine(id)
      notify('Machine retired. Its history is kept.')
      navigate('/machines')
    } catch (error) {
      const e = toApiError(error)
      notify(e.status === 403 ? 'Only an administrator can retire machines.' : e.message, 'error')
      setBusy(false)
      setDialog(undefined)
    }
  }

  return (
    <Async state={state}>{(data) => {
      if (!data) return null
      const [machine, readings, latest] = data
      return (
        <div className="space-y-4">
          <PageHeader title={`${machine.machine_code} · ${machine.machine_name}`}>
            <div className="flex flex-wrap gap-2">
              <button className="btn-secondary" onClick={() => setDialog('edit')}>Edit</button>
              <button className="btn-secondary" onClick={() => setDialog('retire')}>Retire</button>
              <Link className="btn-primary" to={`/predict?machine=${id}`}>New prediction</Link>
            </div>
          </PageHeader>
          <Card title="Machine information">
            <dl className="grid gap-3 text-sm sm:grid-cols-3">
              {([['Current status', <Badge value={machine.status} />], ['Latest assessment', <Badge value={healthOf(latest.items[0])} />], ['Type', machine.machine_type], ['Location', machine.location ?? '—'], ['Installed', machine.installation_date ?? '—'], ['Registered', dateTime(machine.created_at)]] as const)
                .map(([k, v]) => <div key={k}><dt className="text-slate-500">{k}</dt><dd className="font-medium">{v}</dd></div>)}
            </dl>
          </Card>
          <ReadingHistory key={`r${readings.total}`} id={id} />
          <h2 className="text-sm font-semibold text-slate-700">Sensor trends (newest 100 readings)</h2>
          <SensorTrends readings={readings.items} />
          <MachinePredictions key={`p${latest.total}`} machine={machine} />
          {dialog === 'edit' && <MachineForm machine={machine} onClose={() => setDialog(undefined)} onSaved={() => { setDialog(undefined); state.reload() }} />}
          {dialog === 'retire' && (
            <ConfirmDialog title="Retire this machine?" confirmLabel="Retire" busy={busy} onConfirm={retire} onClose={() => setDialog(undefined)}
              message="It is hidden from lists and accepts no more readings. History is kept. This cannot be undone here." />
          )}
        </div>
      )
    }}</Async>
  )
}
