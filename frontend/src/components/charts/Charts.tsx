import type { ReactElement } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, Empty } from '../common/ui'

const COLORS: Record<string, string> = {
  LOW: '#059669', MEDIUM: '#d97706', HIGH: '#ea580c', CRITICAL: '#dc2626',
  Healthy: '#059669', 'At risk': '#dc2626', 'Not assessed': '#94a3b8', 'No alert': '#059669', 'Failure alert': '#dc2626',
}
type Row = object
interface Series { key: string; label: string; color: string }

function Frame({ title, empty, children }: { title: string; empty: boolean; children: ReactElement }) {
  return (
    <Card title={title}>
      {empty ? <Empty message="No data to chart yet." /> : <div className="h-64"><ResponsiveContainer>{children}</ResponsiveContainer></div>}
    </Card>
  )
}
// Counts start at zero with whole-number ticks; measurements scale to their own range.
const axes = (x: string, counts = false) => [
  <CartesianGrid key="g" strokeDasharray="3 3" stroke="#e2e8f0" />,
  <XAxis key="x" dataKey={x} fontSize={12} minTickGap={24} />,
  <YAxis key="y" fontSize={12} width={48} allowDecimals={!counts} domain={counts ? [0, 'auto'] : ['auto', 'auto']} />,
  <Tooltip key="t" />,
]

export const PieCard = ({ title, data }: { title: string; data: { name: string; value: number }[] }) => (
  <Frame title={title} empty={!data.some((d) => d.value)}>
    <PieChart>
      <Pie data={data.filter((d) => d.value)} dataKey="value" nameKey="name" innerRadius={50} outerRadius={85} isAnimationActive={false}>
        {data.filter((d) => d.value).map((d) => <Cell key={d.name} fill={COLORS[d.name]} />)}
      </Pie>
      <Tooltip /><Legend />
    </PieChart>
  </Frame>
)

export const BarCard = ({ title, data, x, series }: { title: string; data: Row[]; x: string; series?: Series[] }) => (
  <Frame title={title} empty={!data.length || (!series && !(data as { value: number }[]).some((d) => d.value))}>
    <BarChart data={data}>
      {axes(x, !series || series.every((s) => s.key !== 'average'))}
      {series
        ? [<Legend key="l" />, ...series.map((s) => <Bar key={s.key} dataKey={s.key} name={s.label} fill={s.color} isAnimationActive={false} />)]
        : <Bar dataKey="value" name="Count" isAnimationActive={false}>{(data as { name: string }[]).map((d) => <Cell key={d.name} fill={COLORS[d.name] ?? '#1d4ed8'} />)}</Bar>}
    </BarChart>
  </Frame>
)

export const AreaCard = ({ title, data, x, series }: { title: string; data: Row[]; x: string; series: Series[] }) => (
  <Frame title={title} empty={!data.length}>
    <AreaChart data={data}>
      {axes(x, true)}<Legend />
      {series.map((s) => <Area key={s.key} dataKey={s.key} name={s.label} stroke={s.color} fill={s.color} fillOpacity={0.2} dot isAnimationActive={false} />)}
    </AreaChart>
  </Frame>
)

export const LineCard = ({ title, data, x, series }: { title: string; data: Row[]; x: string; series: Series[] }) => (
  <Frame title={title} empty={!data.length}>
    <LineChart data={data}>
      {axes(x)}<Legend />
      {series.map((s) => <Line key={s.key} dataKey={s.key} name={s.label} stroke={s.color} isAnimationActive={false} />)}
    </LineChart>
  </Frame>
)
