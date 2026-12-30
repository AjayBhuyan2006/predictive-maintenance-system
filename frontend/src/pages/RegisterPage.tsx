import { useState, type FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { Field } from '../components/common/ui'
import { useAuth } from '../hooks/useAuth'
import { useToast } from '../hooks/useToast'
import { register } from '../services/auth'
import { toApiError } from '../services/http'
import type { Errors } from '../utils/validation'

const FIELDS = [
  ['name', 'Name', 'text', 'name'], ['email', 'Email', 'email', 'username'],
  ['password', 'Password (at least 12 characters)', 'password', 'new-password'], ['repeat', 'Repeat password', 'password', 'new-password'],
] as const

export function RegisterPage() {
  const { email: signedIn, signIn } = useAuth()
  const [form, setForm] = useState({ name: '', email: '', password: '', repeat: '' })
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const notify = useToast()
  if (signedIn) return <Navigate to="/" replace />

  async function submit(event: FormEvent) {
    event.preventDefault()
    const found: Errors = {}
    if (!form.name.trim()) found.name = 'Name is required.'
    if (!/^[^\s@:]+@[^\s@:]+$/.test(form.email.trim())) found.email = 'Enter a valid email address.'
    if (form.password.length < 12 || form.password.length > 128) found.password = 'Use 12 to 128 characters.'
    else if (form.repeat !== form.password) found.repeat = 'The passwords do not match.'
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true)
    try {
      await register(form.name.trim(), form.email.trim(), form.password)
      notify('Account created. You can view data; an administrator can give you more access.')
      await signIn(form.email.trim(), form.password, false)
    } catch (error) {
      const e = toApiError(error)
      setErrors({ ...e.fields, form: e.message })
      setBusy(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} noValidate className="card w-full max-w-sm space-y-4 p-6">
        <h1 className="text-lg font-semibold">Create account</h1>
        {FIELDS.map(([name, label, type, autoComplete]) => (
          <Field key={name} label={label} error={errors[name]}>
            <input className="input" type={type} autoComplete={autoComplete} value={form[name]} aria-invalid={!!errors[name]}
              onChange={(e) => setForm({ ...form, [name]: e.target.value })} />
          </Field>
        ))}
        {errors.form && <p role="alert" className="text-sm text-red-700">{errors.form}</p>}
        <button className="btn-primary w-full" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
        <p className="text-center text-sm">Already have one? <Link className="text-blue-700 underline" to="/login">Log in</Link></p>
      </form>
    </main>
  )
}
