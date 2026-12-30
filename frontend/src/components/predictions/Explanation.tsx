import { useAsync } from '../../hooks/useAsync'
import { explainPrediction } from '../../services/predictions'
import type { Prediction, Reading } from '../../types'
import { Async, Card, Table } from '../common/ui'

export function Explanation({ reading, prediction }: { reading: Reading; prediction: Prediction }) {
  const state = useAsync(() => explainPrediction(reading, prediction.objective), [prediction.prediction_id])
  return (
    <Card title="Important contributing features">
      <Async state={state}>{(e) => (
        <>
          {e.model_version !== prediction.model_version && <p className="mb-2 text-sm text-amber-800">Explained with model {e.model_version}, not the model that made this prediction.</p>}
          <Table empty="No contributions returned." head={['Feature', 'Value', 'Effect on score']}
            rows={e.top_features.map((f) => ({ key: f.feature, cells: [f.feature, Number(f.value.toFixed(2)), `${f.contribution > 0 ? '▲ raises' : '▼ lowers'} ${Math.abs(f.contribution).toFixed(4)}`] }))} />
          <p className="mt-2 text-xs text-slate-500">{e.note}</p>
        </>
      )}</Async>
    </Card>
  )
}
