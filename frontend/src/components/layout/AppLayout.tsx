import { Activity, BarChart3, Bell, Cpu, Gauge, History, LogOut, Menu, PlusCircle, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks/useAuth'
import { useAsync } from '../../hooks/useAsync'
import { health } from '../../services/auth'
import { ErrorBoundary } from '../common/ErrorBoundary'

const LINKS = [
  ['/', 'Dashboard', Gauge], ['/machines', 'Machines', Cpu], ['/predict', 'New prediction', PlusCircle],
  ['/alerts', 'Alerts', Bell], ['/history', 'Prediction history', History], ['/analytics', 'Analytics', BarChart3],
] as const

export function AppLayout() {
  const { email, signOut } = useAuth()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const status = useAsync(health, [pathname])
  useEffect(() => setOpen(false), [pathname])
  if (!email) return <Navigate to="/login" replace state={{ from: pathname }} />
  const ok = status.data?.status === 'ok'

  return (
    <div className="min-h-screen lg:flex">
      {open && <button aria-label="Close menu" className="fixed inset-0 z-20 bg-slate-900/50 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed inset-y-0 left-0 z-30 w-60 shrink-0 bg-slate-900 p-3 text-slate-200 lg:sticky lg:top-0 lg:h-screen ${open ? 'block' : 'hidden lg:block'}`}>
        <div className="mb-4 flex items-center justify-between px-2 py-2 font-semibold text-white">
          <span className="flex items-center gap-2"><Activity aria-hidden className="size-5 text-sky-400" />Maintenance</span>
          <button className="lg:hidden" aria-label="Close menu" onClick={() => setOpen(false)}><X className="size-5" /></button>
        </div>
        <nav aria-label="Main" className="space-y-1">
          {LINKS.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex items-center gap-3 rounded-md px-3 py-2 text-sm ${isActive ? 'bg-blue-700 text-white' : 'hover:bg-slate-800'}`}>
              <Icon aria-hidden className="size-4" />{label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2">
          <button className="btn-secondary lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="size-4" /></button>
          <span className="flex items-center gap-2 text-sm text-slate-600">
            <span aria-hidden className={`size-2 rounded-full ${ok ? 'bg-emerald-500' : 'bg-red-500'}`} />
            {status.loading ? 'Checking system…' : ok ? 'System online' : 'System unavailable'}
          </span>
          <span className="ml-auto hidden truncate text-sm text-slate-500 sm:block">{email}</span>
          <button className="btn-secondary max-sm:ml-auto" onClick={signOut}><LogOut aria-hidden className="size-4" />Sign out</button>
        </header>
        <main className="mx-auto max-w-7xl space-y-4 p-4 md:p-6"><ErrorBoundary key={pathname}><Outlet /></ErrorBoundary></main>
      </div>
    </div>
  )
}
