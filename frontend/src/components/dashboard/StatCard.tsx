import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

export const StatCard = ({ label, value, hint, icon: Icon, to }: { label: string; value: number; hint?: string; icon: LucideIcon; to: string }) => (
  <Link to={to} className="card flex items-start justify-between hover:border-blue-400">
    <span>
      <span className="block text-sm text-slate-500">{label}</span>
      <span className="block text-3xl font-semibold text-slate-900">{value}</span>
      {hint && <span className="block text-xs text-slate-500">{hint}</span>}
    </span>
    <Icon aria-hidden className="size-6 text-slate-400" />
  </Link>
)
