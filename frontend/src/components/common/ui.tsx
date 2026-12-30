import { AlertCircle, Inbox, RefreshCw } from 'lucide-react'
import type { ReactNode } from 'react'
import { MAX_ROWS } from '../../services/http'

const TONES: Record<string, string> = {
  LOW: 'bg-emerald-100 text-emerald-800', MEDIUM: 'bg-amber-100 text-amber-900', HIGH: 'bg-orange-100 text-orange-900', CRITICAL: 'bg-red-100 text-red-800',
  active: 'bg-emerald-100 text-emerald-800', maintenance: 'bg-amber-100 text-amber-900', inactive: 'bg-slate-200 text-slate-700', retired: 'bg-slate-200 text-slate-700',
  open: 'bg-red-100 text-red-800', acknowledged: 'bg-amber-100 text-amber-900', resolved: 'bg-emerald-100 text-emerald-800',
  Healthy: 'bg-emerald-100 text-emerald-800', 'At risk': 'bg-red-100 text-red-800', 'Not assessed': 'bg-slate-200 text-slate-700',
}
export const Badge = ({ value }: { value: string }) => (
  <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-semibold capitalize ${TONES[value] ?? ''}`}>{value.toLowerCase()}</span>
)

export const PageHeader = ({ title, note, children }: { title: string; note?: string; children?: ReactNode }) => (
  <div className="flex flex-wrap items-end justify-between gap-3">
    <div><h1 className="text-xl font-semibold text-slate-900">{title}</h1>{note && <p className="text-sm text-slate-500">{note}</p>}</div>
    {children}
  </div>
)

export const Card = ({ title, children, className = '' }: { title?: string; children: ReactNode; className?: string }) => (
  <section className={`card min-w-0 ${className}`}>{title && <h2 className="mb-3 text-sm font-semibold text-slate-700">{title}</h2>}{children}</section>
)

export function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      <span className="mb-1 block">{label}</span>
      {children}
      {error && <span role="alert" className="mt-1 block text-xs font-normal text-red-700">{error}</span>}
    </label>
  )
}

export const Skeleton = () => (
  <div role="status" aria-label="Loading" className="space-y-3">
    {[1, 2, 3].map((i) => <div key={i} className="h-16 animate-pulse rounded-lg bg-slate-200" />)}
  </div>
)

export const Empty = ({ message }: { message: string }) => (
  <div className="flex flex-col items-center gap-2 py-8 text-sm text-slate-500"><Inbox aria-hidden className="size-6" />{message}</div>
)

/** Loading, error and content states for one request. */
export function Async<T>({ state, children }: { state: { data?: T; error?: string; loading: boolean; reload: () => void }; children: (data: T) => ReactNode }) {
  if (state.error) return (
    <div role="alert" className="card flex flex-wrap items-center gap-3 border-red-200 text-sm text-red-800">
      <AlertCircle aria-hidden className="size-5" />{state.error}
      <button className="btn-secondary" onClick={state.reload}>Try again</button>
    </div>
  )
  if (state.data === undefined) return <Skeleton />
  return (
    <div aria-busy={state.loading} className={state.loading ? 'opacity-60' : ''}>
      <div className="mb-2 flex justify-end">
        <button className="btn-secondary" disabled={state.loading} onClick={state.reload}><RefreshCw aria-hidden className={`size-4 ${state.loading ? 'animate-spin' : ''}`} />Refresh</button>
      </div>
      {children(state.data)}
    </div>
  )
}

export function Table({ head, rows, empty }: { head: string[]; rows: { key: string | number; cells: ReactNode[] }[]; empty: string }) {
  if (!rows.length) return <Empty message={empty} />
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead><tr>{head.map((h) => <th key={h} scope="col" className="th">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r) => <tr key={r.key}>{r.cells.map((c, i) => <td key={i} className="td">{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  )
}

export function Pager({ total, limit, offset, onChange }: { total: number; limit: number; offset: number; onChange: (o: number) => void }) {
  return (
    <div className="mt-3 flex items-center justify-between gap-2 text-sm text-slate-600">
      <span>{total ? `${offset + 1}–${Math.min(offset + limit, total)} of ${total}` : '0 records'}</span>
      <span className="flex gap-2">
        <button className="btn-secondary" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}>Previous</button>
        <button className="btn-secondary" disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}>Next</button>
      </span>
    </div>
  )
}

export const Truncated = ({ total }: { total: number }) =>
  total > MAX_ROWS ? <p className="text-sm text-amber-800">Figures use the newest {MAX_ROWS} of {total} records.</p> : null
