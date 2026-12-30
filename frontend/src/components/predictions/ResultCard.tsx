import { Link } from 'react-router-dom'
import type { ReadingResult } from '../../types'
import { score } from '../../utils/format'
import { Badge, Card } from '../common/ui'

export function ResultCard({ result: { prediction: p, alert } }: { result: ReadingResult }) {
  const rows = [
    ['Predicted class', p.predicted_failure ? '1: failure alert' : '0: no alert'],
    ['Failure probability (model score)', score(p.failure_probability)],
    ['Risk category', <Badge value={p.risk_level} />],
    ['Model version', p.model_version],
    ['Alert threshold', p.alert_threshold],
  ] as const
  return (
    <Card title="Prediction result">
      <dl className="divide-y divide-slate-100 text-sm">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between gap-3 py-2"><dt className="text-slate-500">{k}</dt><dd className="font-semibold">{v}</dd></div>)}
      </dl>
      <p className="mt-2 text-xs text-slate-500">The score ranks risk; it is not a calibrated chance of failure.</p>
      {p.warnings.length > 0 && <ul className="mt-3 list-disc rounded-md bg-amber-50 p-3 pl-7 text-sm text-amber-900">{p.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
      {alert && <p className="mt-3 text-sm text-red-800">Alert #{alert.id} is {alert.status} (seen {alert.occurrence_count}×). <Link className="underline" to="/alerts">View alerts</Link></p>}
    </Card>
  )
}
