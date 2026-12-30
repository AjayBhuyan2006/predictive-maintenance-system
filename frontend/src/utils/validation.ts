import type { SensorValues } from '../types'

export type Errors = Record<string, string>

// Same limits as the backend. The server remains the authority.
export const SENSOR_FIELDS: { name: keyof SensorValues; label: string; unit: string; min: number; max: number; exclusiveMin?: boolean }[] = [
  { name: 'air_temperature_k', label: 'Air temperature', unit: 'K', min: 200, max: 400 },
  { name: 'process_temperature_k', label: 'Process temperature', unit: 'K', min: 200, max: 450 },
  { name: 'rotational_speed_rpm', label: 'Rotational speed', unit: 'rpm', min: 0, max: 20000, exclusiveMin: true },
  { name: 'torque_nm', label: 'Torque', unit: 'Nm', min: 0, max: 1000, exclusiveMin: true },
  { name: 'tool_wear_min', label: 'Tool wear', unit: 'min', min: 0, max: 10000 },
]

export function validateReading(form: Record<string, string>) {
  const errors: Errors = {}
  if (!form.machine_id) errors.machine_id = 'Select a machine.'
  const values = {} as SensorValues
  for (const f of SENSOR_FIELDS) {
    const raw = (form[f.name] ?? '').trim()
    const value = Number(raw)
    if (!raw) errors[f.name] = `${f.label} is required.`
    else if (!Number.isFinite(value)) errors[f.name] = 'Enter a number.'
    else if (value > f.max || value < f.min || (f.exclusiveMin && value === f.min))
      errors[f.name] = `Must be ${f.exclusiveMin ? 'above' : 'at least'} ${f.min} and at most ${f.max} ${f.unit}.`
    values[f.name] = value
  }
  if (!errors.air_temperature_k && !errors.process_temperature_k && values.process_temperature_k <= values.air_temperature_k)
    errors.process_temperature_k = 'Must be higher than the air temperature.'
  return { errors, values }
}

export function validateMachine(form: Record<string, string>) {
  const errors: Errors = {}
  if (!/^[A-Za-z0-9._-]{1,50}$/.test(form.machine_code.trim())) errors.machine_code = 'Required: up to 50 letters, digits, dot, dash or underscore.'
  if (!form.machine_name.trim() || form.machine_name.trim().length > 100) errors.machine_name = 'Required, up to 100 characters.'
  if (form.location.trim().length > 100) errors.location = 'Up to 100 characters.'
  return errors
}
