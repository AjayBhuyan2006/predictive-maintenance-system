import { useState } from 'react'
import { useToast } from '../../hooks/useToast'
import { setAlertStatus } from '../../services/alerts'
import { toApiError } from '../../services/http'
import type { Alert, Machine } from '../../types'
import { dateTime, machineLabel } from '../../utils/format'
import { ConfirmDialog } from '../common/Dialog'
import { Badge, Empty } from '../common/ui'

export function AlertList({ alerts, machines, onChanged }: { alerts: Alert[]; machines: Machine[]; onChanged: () => void }) {
  const [pending, setPending] = useState<{ alert: Alert; status: 'acknowledged' | 'resolved' }>()
  const [busy, setBusy] = useState(false)
  const notify = useToast()

  async function confirm() {
    if (!pending) return
    setBusy(true)
    try {
      await setAlertStatus(pending.alert.id, pending.status)
      notify(`Alert #${pending.alert.id} ${pending.status}.`)
    } catch (error) {
      const e = toApiError(error)
      notify(e.status === 403 ? 'Your role cannot change alerts.' : e.message, 'error')
    }
    setBusy(false)
    setPending(undefined)
    onChanged()
  }

  if (!alerts.length) return <Empty message="No alerts match." />
  return (
    <>
      <ul className="space-y-3">
        {alerts.map((a) => (
          <li key={a.id} className="card flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2"><Badge value={a.severity} /><Badge value={a.status} /><strong className="text-sm">{machineLabel(machines, a.machine_id)}</strong></div>
              <p className="text-sm">{a.message}</p>
              <p className="text-xs text-slate-500">Opened {dateTime(a.created_at)} · last seen {dateTime(a.last_seen_at)} · {a.occurrence_count}×{a.resolved_at && ` · resolved ${dateTime(a.resolved_at)}`}</p>
            </div>
            <div className="flex gap-2">
              {a.status === 'open' && <button className="btn-secondary" onClick={() => setPending({ alert: a, status: 'acknowledged' })}>Acknowledge</button>}
              {a.status !== 'resolved' && <button className="btn-primary" onClick={() => setPending({ alert: a, status: 'resolved' })}>Resolve</button>}
            </div>
          </li>
        ))}
      </ul>
      {pending && (
        <ConfirmDialog
          title={pending.status === 'resolved' ? 'Resolve this alert?' : 'Acknowledge this alert?'}
          message={pending.status === 'resolved' ? 'Resolved is final. A new occurrence opens a new alert.' : 'This records that someone is looking into it.'}
          confirmLabel={pending.status === 'resolved' ? 'Resolve' : 'Acknowledge'}
          busy={busy} onConfirm={confirm} onClose={() => setPending(undefined)}
        />
      )}
    </>
  )
}
