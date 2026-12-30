import { useState, type FormEvent } from 'react'
import { useToast } from '../../hooks/useToast'
import { toApiError } from '../../services/http'
import { createMachine, updateMachine } from '../../services/machines'
import type { Machine, MachineInput } from '../../types'
import { validateMachine, type Errors } from '../../utils/validation'
import { Dialog } from '../common/Dialog'
import { Field } from '../common/ui'

export function MachineForm({ machine, onClose, onSaved }: { machine?: Machine; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState({
    machine_code: machine?.machine_code ?? '', machine_name: machine?.machine_name ?? '', machine_type: machine?.machine_type ?? 'M',
    location: machine?.location ?? '', status: machine?.status ?? 'active', installation_date: machine?.installation_date ?? '',
  })
  const [errors, setErrors] = useState<Errors>({})
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)
  const notify = useToast()

  async function submit(event: FormEvent) {
    event.preventDefault()
    const found = validateMachine(form)
    setErrors(found)
    setFailure('')
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      const body = { ...form, location: form.location.trim() || null, installation_date: form.installation_date || null } as MachineInput
      await (machine ? updateMachine(machine.id, body) : createMachine(body))
      notify(machine ? 'Machine updated.' : 'Machine registered.')
      onSaved()
    } catch (error) {
      const e = toApiError(error)
      setErrors(e.fields)
      setFailure(e.status === 403 ? 'Only an administrator can register or change machines.' : e.message)
      setBusy(false)
    }
  }
  const bind = (name: keyof typeof form) => ({
    className: 'input', value: form[name], 'aria-invalid': !!errors[name],
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [name]: e.target.value }),
  })

  return (
    <Dialog title={machine ? 'Edit machine' : 'Register a machine'} onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid gap-3 sm:grid-cols-2">
        <Field label="Machine code" error={errors.machine_code}><input {...bind('machine_code')} /></Field>
        <Field label="Machine name" error={errors.machine_name}><input {...bind('machine_name')} /></Field>
        <Field label="Machine type" error={errors.machine_type}><select {...bind('machine_type')}><option>L</option><option>M</option><option>H</option></select></Field>
        <Field label="Status" error={errors.status}><select {...bind('status')}><option value="active">Active</option><option value="maintenance">Maintenance</option><option value="inactive">Inactive</option></select></Field>
        <Field label="Location (optional)" error={errors.location}><input {...bind('location')} /></Field>
        <Field label="Installation date (optional)" error={errors.installation_date}><input type="date" {...bind('installation_date')} /></Field>
        {failure && <p role="alert" className="text-sm text-red-700 sm:col-span-2">{failure}</p>}
        <div className="flex justify-end gap-2 sm:col-span-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>{busy ? 'Saving…' : machine ? 'Save changes' : 'Register'}</button>
        </div>
      </form>
    </Dialog>
  )
}
