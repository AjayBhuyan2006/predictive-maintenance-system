import type { Reading } from '../../types'
import { dateTime } from '../../utils/format'
import { LineCard } from './Charts'

/** `readings` arrive newest first; charts run oldest to newest. Separate charts keep the scales readable. */
export function SensorTrends({ readings }: { readings: Reading[] }) {
  const data = [...readings].reverse().map((r) => ({ ...r, time: dateTime(r.recorded_at) }))
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <LineCard title="Temperatures (K)" data={data} x="time" series={[{ key: 'air_temperature_k', label: 'Air', color: '#0284c7' }, { key: 'process_temperature_k', label: 'Process', color: '#dc2626' }]} />
      <LineCard title="Rotational speed (rpm)" data={data} x="time" series={[{ key: 'rotational_speed_rpm', label: 'Speed', color: '#1d4ed8' }]} />
      <LineCard title="Torque (Nm)" data={data} x="time" series={[{ key: 'torque_nm', label: 'Torque', color: '#7c3aed' }]} />
      <LineCard title="Tool wear (min)" data={data} x="time" series={[{ key: 'tool_wear_min', label: 'Tool wear', color: '#b45309' }]} />
    </div>
  )
}
