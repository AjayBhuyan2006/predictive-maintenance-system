import { useState } from 'react'
import { Async, Card, Field, PageHeader, Pager, Truncated } from '../components/common/ui'
import { PredictionTable } from '../components/predictions/PredictionTable'
import { useAsync } from '../hooks/useAsync'
import { listAllMachines } from '../services/machines'
import { allPredictions, listPredictions } from '../services/predictions'
import { RISK_LEVELS } from '../types'
import { dayRange, machineLabel } from '../utils/format'

const LIMIT = 15

export function HistoryPage() {
  const [f, setF] = useState({ search: '', machine: '', risk: '', from: '', to: '', offset: 0 })
  const set = (patch: Partial<typeof f>) => setF({ ...f, offset: 0, ...patch })
  const machines = useAsync(() => listAllMachines(true), [])
  const invalid = f.from && f.to && f.from > f.to
  const searching = f.search.trim().toLowerCase()

  const state = useAsync(async () => {
    const filters = { machine_id: f.machine ? Number(f.machine) : undefined, risk_level: f.risk || undefined, ...(invalid ? {} : dayRange(f.from, f.to)) }
    if (!searching) return listPredictions({ ...filters, limit: LIMIT, offset: f.offset })
    // The API has no text search, so matching happens here over the filtered records.
    const [all, list] = await Promise.all([allPredictions(filters), listAllMachines(true)])
    const found = all.items.filter((p) => `${machineLabel(list, p.machine_id)} ${p.prediction_id} ${p.model_version}`.toLowerCase().includes(searching))
    return { items: found.slice(f.offset, f.offset + LIMIT), total: found.length, limit: LIMIT, offset: f.offset, scanned: all.total }
  }, [searching, f.machine, f.risk, f.from, f.to, f.offset])

  return (
    <>
      <PageHeader title="Prediction history" />
      <div className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Field label="Search"><input className="input" placeholder="Machine or prediction ID" value={f.search} onChange={(e) => set({ search: e.target.value })} /></Field>
        <Field label="Machine">
          <select className="input" value={f.machine} onChange={(e) => set({ machine: e.target.value })}>
            <option value="">All</option>{machines.data?.map((m) => <option key={m.id} value={m.id}>{m.machine_code}</option>)}
          </select>
        </Field>
        <Field label="Risk level"><select className="input" value={f.risk} onChange={(e) => set({ risk: e.target.value })}><option value="">All</option>{RISK_LEVELS.map((r) => <option key={r}>{r}</option>)}</select></Field>
        <Field label="From"><input type="date" className="input" value={f.from} onChange={(e) => set({ from: e.target.value })} /></Field>
        <Field label="To" error={invalid ? 'Must not be before “From”. Dates are ignored.' : undefined}><input type="date" className="input" value={f.to} onChange={(e) => set({ to: e.target.value })} /></Field>
      </div>
      <Async state={state}>{(page) => (
        <Card>
          {'scanned' in page && <Truncated total={page.scanned as number} />}
          <PredictionTable items={page.items} machines={machines.data ?? []} />
          <Pager {...page} onChange={(offset) => setF({ ...f, offset })} />
        </Card>
      )}</Async>
    </>
  )
}
