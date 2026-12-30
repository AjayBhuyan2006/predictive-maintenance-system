// @vitest-environment jsdom
// Component tests. The service layer is mocked: these check UI behaviour, not the API (see scripts/e2e_check.py).
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { PredictionTable } from '../components/predictions/PredictionTable'
import { AuthProvider } from '../hooks/useAuth'
import { ToastProvider } from '../hooks/useToast'
import { toApiError } from '../services/http'
import * as auth from '../services/auth'
import * as machines from '../services/machines'
import * as readings from '../services/readings'
import { validateReading } from '../utils/validation'

vi.mock('../services/auth', () => ({
  restoreSession: vi.fn(() => sessionStorage.getItem('user')), logout: vi.fn(), login: vi.fn(), register: vi.fn(),
  health: vi.fn(() => Promise.resolve({ status: 'ok' })),
}))
vi.mock('../services/machines', () => ({ listAllMachines: vi.fn(), createMachine: vi.fn(), updateMachine: vi.fn(), retireMachine: vi.fn(), getMachine: vi.fn() }))
vi.mock('../services/readings', () => ({ submitReading: vi.fn(), listReadings: vi.fn() }))

const machine = { id: 1, machine_code: 'DEMO-1', machine_name: 'Demo', machine_type: 'M' as const, location: null, status: 'active' as const, installation_date: null, created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z', deleted_at: null }
const open = (path: string) => render(
  <MemoryRouter initialEntries={[path]}><ToastProvider><AuthProvider><App /></AuthProvider></ToastProvider></MemoryRouter>,
)

beforeEach(() => { vi.mocked(machines.listAllMachines).mockResolvedValue([machine]) })
afterEach(() => { cleanup(); sessionStorage.clear(); vi.clearAllMocks() })

test('a protected page redirects to login, which validates its fields', async () => {
  open('/machines')
  await userEvent.click(await screen.findByRole('button', { name: 'Log in' }))
  expect(screen.getByText('Enter a valid email address.')).toBeTruthy()
  expect(screen.getByText('Password is required.')).toBeTruthy()
})

test('register page checks that the passwords match before sending', async () => {
  open('/register')
  await userEvent.type(await screen.findByLabelText('Name'), 'A')
  await userEvent.type(screen.getByLabelText('Email'), 'a@example.test')
  await userEvent.type(screen.getByLabelText(/^Password/), 'a-long-password-1')
  await userEvent.type(screen.getByLabelText('Repeat password'), 'different')
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  expect(screen.getByText('The passwords do not match.')).toBeTruthy()
  expect(auth.register).not.toHaveBeenCalled()
})

test('machines page lists, searches and shows an empty result', async () => {
  sessionStorage.setItem('user', 'a@example.test')
  open('/machines')
  expect(await screen.findByText('DEMO-1')).toBeTruthy()
  await userEvent.type(screen.getByLabelText('Search machines'), 'zzz')
  expect(screen.getByText('No machines match.')).toBeTruthy()
})

test('a failed load shows an error with retry', async () => {
  sessionStorage.setItem('user', 'a@example.test')
  vi.mocked(machines.listAllMachines).mockRejectedValue({})
  open('/machines')
  expect((await screen.findByRole('alert')).textContent).toContain('Cannot reach the API')
  expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy()
})

test('the sensor form does not submit invalid input', async () => {
  sessionStorage.setItem('user', 'a@example.test')
  open('/predict')
  await userEvent.click(await screen.findByRole('button', { name: 'Save reading and predict' }))
  expect(screen.getByText('Select a machine.')).toBeTruthy()
  expect(readings.submitReading).not.toHaveBeenCalled()
})

test('reading validation', () => {
  const good = { machine_id: '1', air_temperature_k: '300', process_temperature_k: '310', rotational_speed_rpm: '1500', torque_nm: '40', tool_wear_min: '0' }
  expect(validateReading(good).errors).toEqual({})
  expect(Object.keys(validateReading({ ...good, torque_nm: '0', process_temperature_k: '299', tool_wear_min: 'x' }).errors).sort())
    .toEqual(['process_temperature_k', 'tool_wear_min', 'torque_nm'])
})

test('API errors become safe messages', () => {
  expect(toApiError({ response: { status: 500, data: '<html>Traceback</html>' } }).message).not.toContain('Traceback')
  expect(toApiError({ code: 'ECONNABORTED' }).timedOut).toBe(true)
})

test('prediction table shows the values it is given', () => {
  render(<MemoryRouter><PredictionTable machines={[machine]} items={[{ prediction_id: 'x', machine_id: 1, sensor_reading_id: 1, created_at: '2026-01-01T00:00:00Z', predicted_failure: 1, failure_probability: 0.8086, risk_level: 'CRITICAL', model_version: '1.0.1', objective: 'A', alert_threshold: 0.215, warnings: [] }]} /></MemoryRouter>)
  for (const text of ['0.8086', 'Failure alert', 'critical', '1.0.1']) expect(screen.getByText(text)).toBeTruthy()
})
