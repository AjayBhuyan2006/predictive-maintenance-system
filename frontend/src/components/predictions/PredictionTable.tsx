import { Link } from 'react-router-dom'
import type { Machine, Prediction } from '../../types'
import { dateTime, machineLabel, score } from '../../utils/format'
import { Badge, Table } from '../common/ui'

export const PredictionTable = ({ items, machines }: { items: Prediction[]; machines: Machine[] }) => (
  <Table
    empty="No predictions found."
    head={['Time', 'Machine', 'Outcome', 'Model score', 'Risk', 'Model']}
    rows={items.map((p) => ({
      key: p.prediction_id,
      cells: [
        dateTime(p.created_at),
        p.machine_id && machines.some((m) => m.id === p.machine_id && !m.deleted_at)
          ? <Link className="text-blue-700 hover:underline" to={`/machines/${p.machine_id}`}>{machineLabel(machines, p.machine_id)}</Link>
          : machineLabel(machines, p.machine_id),
        p.predicted_failure ? 'Failure alert' : 'No alert',
        score(p.failure_probability),
        <Badge value={p.risk_level} />,
        p.model_version,
      ],
    }))}
  />
)
