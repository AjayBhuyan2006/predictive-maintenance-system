import { useState } from 'react'
import { AlertList } from '../components/alerts/AlertList'
import { Async, PageHeader, Pager } from '../components/common/ui'
import { useAsync } from '../hooks/useAsync'
import { listAlerts } from '../services/alerts'
import { listAllMachines } from '../services/machines'
import { RISK_LEVELS } from '../types'

export function AlertsPage() {
  const [filter, setFilter] = useState({ status: 'open', severity: '', machine: '', offset: 0 })
  const state = useAsync(() => Promise.all([
    listAlerts({ status: filter.status || undefined, severity: filter.severity || undefined, machine_id: filter.machine || undefined, limit: 10, offset: filter.offset }),
    listAllMachines(true),
  ]), [filter.status, filter.severity, filter.machine, filter.offset])
  const machines = useAsync(() => listAllMachines(true), [])
  return (
    <>
      <PageHeader title="Maintenance alerts" />
      <div className="flex flex-wrap gap-3">
        <select className="input max-w-48" aria-label="Alert status" value={filter.status} onChange={(e) => setFilter({ ...filter, status: e.target.value, offset: 0 })}>
          <option value="">All statuses</option><option value="open">Open</option><option value="acknowledged">Acknowledged</option><option value="resolved">Resolved</option>
        </select>
        <select className="input max-w-48" aria-label="Severity" value={filter.severity} onChange={(e) => setFilter({ ...filter, severity: e.target.value, offset: 0 })}>
          <option value="">All severities</option>{RISK_LEVELS.map((r) => <option key={r}>{r}</option>)}
        </select>
        <select className="input max-w-48" aria-label="Machine" value={filter.machine} onChange={(e) => setFilter({ ...filter, machine: e.target.value, offset: 0 })}>
          <option value="">All machines</option>{machines.data?.map((m) => <option key={m.id} value={m.id}>{m.machine_code}</option>)}
        </select>
      </div>
      <Async state={state}>{([page, machines]) => (
        <>
          <AlertList alerts={page.items} machines={machines} onChanged={() => {
            if (page.items.length === 1 && filter.offset) setFilter({ ...filter, offset: filter.offset - 10 })
            else state.reload()
          }} />
          <Pager {...page} onChange={(offset) => setFilter({ ...filter, offset })} />
        </>
      )}</Async>
    </>
  )
}
