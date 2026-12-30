import { Activity } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { Field } from '../components/common/ui'
import { useAuth } from '../hooks/useAuth'
import { toApiError } from '../services/http'
import type { Errors } from '../utils/validation'

export function LoginPage() {
  const { email: signedIn, signIn } = useAuth()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [errors, setErrors] = useState<Errors>({})
  const [busy, setBusy] = useState(false)
  const expired = sessionStorage.getItem('pm.expired') === '1'
  if (signedIn) return <Navigate to={from} replace />

  async function submit(event: FormEvent) {
    event.preventDefault()
    const found: Errors = {}
    if (!/^[^\s@:]+@[^\s@:]+$/.test(email.trim())) found.email = 'Enter a valid email address.'
    if (!password) found.password = 'Password is required.'
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true)
    sessionStorage.removeItem('pm.expired')
    try {
      await signIn(email.trim(), password, remember)
    } catch (error) {
      const e = toApiError(error)
      setErrors({ form: e.status === 401 ? 'Wrong email or password.' : e.message })
      setBusy(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} noValidate className="card w-full max-w-sm space-y-4 p-6">
        <h1 className="flex items-center gap-2 text-lg font-semibold"><Activity aria-hidden className="size-5 text-blue-700" />Predictive Maintenance</h1>
        {expired && !errors.form && <p role="status" className="text-sm text-amber-800">Your login is no longer accepted. Sign in again.</p>}
        <Field label="Email" error={errors.email}><input className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} aria-invalid={!!errors.email} /></Field>
        <Field label="Password" error={errors.password}><input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} aria-invalid={!!errors.password} /></Field>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />Stay signed in after refresh (this tab only)</label>
        {errors.form && <p role="alert" className="text-sm text-red-700">{errors.form}</p>}
        <button className="btn-primary w-full" disabled={busy}>{busy ? 'Signing in…' : 'Log in'}</button>
        <p className="text-center text-sm">No account? <Link className="text-blue-700 underline" to="/register">Create one</Link></p>
      </form>
    </main>
  )
}
