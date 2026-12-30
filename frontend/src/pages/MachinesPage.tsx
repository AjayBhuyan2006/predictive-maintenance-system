import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Async, Badge, Card, PageHeader, Pager, Table } from '../components/common/ui'
import { MachineForm } from '../components/machines/MachineForm'
import { useAsync } from '../hooks/useAsync'
import { listAllMachines } from '../services/machines'

export function MachinesPage() {
  const state = useAsync(() => listAllMachines(), [])
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [adding, setAdding] = useState(false)
  const [offset, setOffset] = useState(0)
  return (
    <>
      <PageHeader title="Machines"><button className="btn-primary" onClick={() => setAdding(true)}><Plus aria-hidden className="size-4" />Register machine</button></PageHeader>
      <div className="flex flex-wrap gap-3">
        <input className="input max-w-xs" aria-label="Search machines" placeholder="Search code, name or location" value={search} onChange={(e) => { setSearch(e.target.value); setOffset(0) }} />
        <select className="input max-w-48" aria-label="Filter by status" value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0) }}>
          <option value="">All statuses</option><option value="active">Active</option><option value="maintenance">Maintenance</option><option value="inactive">Inactive</option>
        </select>
      </div>
      <Async state={state}>{(machines) => {
        const shown = machines.filter((m) => (!status || m.status === status) && `${m.machine_code} ${m.machine_name} ${m.location ?? ''}`.toLowerCase().includes(search.trim().toLowerCase()))
        return (
          <Card>
            <Table
              empty={machines.length ? 'No machines match.' : 'No machines registered yet.'}
              head={['Code', 'Name', 'Type', 'Location', 'Status', '']}
              rows={shown.slice(offset, offset + 15).map((m) => ({ key: m.id, cells: [m.machine_code, m.machine_name, m.machine_type, m.location ?? '—', <Badge value={m.status} />, <Link className="text-blue-700 hover:underline" to={`/machines/${m.id}`}>View details</Link>] }))}
            />
            <Pager total={shown.length} limit={15} offset={offset} onChange={setOffset} />
          </Card>
        )
      }}</Async>
      {adding && <MachineForm onClose={() => setAdding(false)} onSaved={() => { setAdding(false); state.reload() }} />}
    </>
  )
}
