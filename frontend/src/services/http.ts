import axios, { AxiosError } from 'axios'
import type { Page } from '../types'

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 30000,
  // fetch without browser-managed credentials: stops the browser's own Basic-auth popup on a 401.
  adapter: 'fetch',
  withCredentials: false,
})

let unauthorized = () => {}
export const onUnauthorized = (handler: () => void) => { unauthorized = handler }
// Registered when the module loads, so even the very first request is covered.
http.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401) unauthorized()
  return Promise.reject(error)
})

export interface ApiError { status?: number; message: string; fields: Record<string, string>; timedOut?: boolean }

export function toApiError(error: unknown): ApiError {
  const e = error as AxiosError<{ error?: { message: string; details: { field: string | null; message: string }[] } }>
  const status = e.response?.status
  const body = e.response?.data?.error
  const fields: Record<string, string> = {}
  const general: string[] = []
  body?.details?.forEach((d) => (d.field ? (fields[d.field] = d.message) : general.push(d.message)))
  const timedOut = e.code === 'ECONNABORTED' || e.code === 'ETIMEDOUT'
  const message = timedOut
    ? 'The server took too long to answer. Try again.'
    : !e.response || (!body && (status ?? 0) >= 500)
    ? 'Cannot reach the API. Check your connection and that the backend server is running.'
    : !body
    ? `The request failed (${status}).`
    : [body.message, ...general, ...Object.entries(fields).map(([k, v]) => `${k}: ${v}`)].join(' ')
  return { status, message, fields, timedOut }
}

// Identical GETs that are already on their way are shared instead of sent twice.
const pending = new Map<string, Promise<unknown>>()
http.interceptors.request.use((config) => {
  if (config.method !== 'get') pending.clear()     // never reuse a read that started before a change
  return config
})

export function get<T>(url: string, params?: object): Promise<T> {
  const key = `${url}?${JSON.stringify(params ?? {})}`
  let request = pending.get(key) as Promise<T> | undefined
  if (!request) {
    request = http.get<T>(url, { params }).then((r) => r.data)
    pending.set(key, request)
    const forget = () => { if (pending.get(key) === request) pending.delete(key) }
    request.then(forget, forget)
  }
  return request
}

export const MAX_ROWS = 2000

/** Follows the API's pagination (100 per request) up to MAX_ROWS. `total` shows whether rows were left out. */
export async function getAll<T>(url: string, params: object = {}): Promise<{ items: T[]; total: number }> {
  const items: T[] = []
  let total = 0
  do {
    const page = await get<Page<T>>(url, { ...params, limit: 100, offset: items.length })
    total = page.total
    if (!page.items.length) break
    items.push(...page.items)
  } while (items.length < Math.min(total, MAX_ROWS))
  return { items, total }
}
