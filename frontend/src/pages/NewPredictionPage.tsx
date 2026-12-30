import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Async, Card, Empty, Field, PageHeader } from '../components/common/ui'
import { Explanation } from '../components/predictions/Explanation'
import { ResultCard } from '../components/predictions/ResultCard'
import { useAsync } from '../hooks/useAsync'
import { useToast } from '../hooks/useToast'
import { toApiError } from '../services/http'
import { listAllMachines } from '../services/machines'
import { submitReading } from '../services/readings'
import type { ReadingResult } from '../types'
import { SENSOR_FIELDS, validateReading, type Errors } from '../utils/validation'

export function NewPredictionPage() {
  const machines = useAsync(() => listAllMachines(), [])
  const [params] = useSearchParams()
  const [form, setForm] = useState<Record<string, string>>({ machine_id: params.get('machine') ?? '' })
  const [errors, setErrors] = useState<Errors>({})
  const [failure, setFailure] = useState('')
  const [result, setResult] = useState<ReadingResult>()
  const [busy, setBusy] = useState(false)
  const notify = useToast()
  const change = (name: string, value: string) => { setForm({ ...form, [name]: value }); setResult(undefined) }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const { errors: found, values } = validateReading(form)
    setErrors(found)
    setFailure('')
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      setResult(await submitReading(Number(form.machine_id), values))
      notify('Reading saved and assessed.')
    } catch (error) {
      const e = toApiError(error)
      setErrors(e.fields)
      setFailure(e.status === 403 ? 'Your role cannot submit readings.'
        : e.timedOut || !e.status ? `${e.message} The reading may already be saved: check the machine's history before submitting again.`
        : e.message)
    }
    setBusy(false)
  }

  return (
    <>
      <PageHeader title="New prediction" note="Submitting saves the reading to the machine's history and may raise an alert." />
      <Async state={machines}>{(list) => !list.length ? <Card><Empty message="Register a machine first." /><Link className="btn-primary" to="/machines">Go to machines</Link></Card> : (
        <div className="grid items-start gap-4 lg:grid-cols-2">
          <Card title="Sensor reading">
            <form onSubmit={submit} noValidate className="grid gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <Field label="Machine" error={errors.machine_id}>
                  <select className="input" value={form.machine_id} aria-invalid={!!errors.machine_id} onChange={(e) => change('machine_id', e.target.value)}>
                    <option value="">Select a machine</option>
                    {list.map((m) => <option key={m.id} value={m.id}>{m.machine_code} · {m.machine_name} (type {m.machine_type})</option>)}
                  </select>
                </Field>
              </div>
              {SENSOR_FIELDS.map((f) => (
                <Field key={f.name} label={`${f.label} (${f.unit})`} error={errors[f.name]}>
                  <input className="input" inputMode="decimal" value={form[f.name] ?? ''} aria-invalid={!!errors[f.name]} onChange={(e) => change(f.name, e.target.value)} />
                </Field>
              ))}
              {failure && <p role="alert" className="text-sm text-red-700 sm:col-span-2">{failure}</p>}
              <button className="btn-primary sm:col-span-2" disabled={busy}>{busy ? 'Assessing…' : 'Save reading and predict'}</button>
            </form>
          </Card>
          {result ? (
            <div className="space-y-4">
              <ResultCard result={result} />
              <Explanation reading={result.reading} prediction={result.prediction} />
            </div>
          ) : <Card title="Prediction result"><Empty message="Submit a reading to see the result." /></Card>}
        </div>
      )}</Async>
    </>
  )
}
