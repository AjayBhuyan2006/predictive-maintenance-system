import { http } from './http'
import type { Health } from '../types'

const KEY = 'pm.auth'

function setHeader(token: string | null) {
  if (token) http.defaults.headers.common.Authorization = `Basic ${token}`
  else delete http.defaults.headers.common.Authorization
}

export function restoreSession(): string | null {
  const saved = sessionStorage.getItem(KEY)
  if (!saved) return null
  try {
    const { email, token } = JSON.parse(saved)
    setHeader(token)
    return email as string
  } catch {
    sessionStorage.removeItem(KEY)     // unreadable entry: sign in again
    return null
  }
}

/** Creates a viewer account. The server refuses if sign-up is turned off. */
export const register = (name: string, email: string, password: string) => http.post('/auth/register', { name, email, password })

export function logout() {
  sessionStorage.removeItem('pm.expired')
  sessionStorage.removeItem(KEY)
  setHeader(null)
}

/** The API uses HTTP Basic and has no login endpoint, so credentials are checked on a protected route. */
export async function login(email: string, password: string, remember: boolean) {
  const bytes = new TextEncoder().encode(`${email}:${password}`)
  const token = btoa(String.fromCharCode(...bytes))
  setHeader(token)
  try {
    await http.get('/machines', { params: { limit: 1 } })
  } catch (error) {
    logout()
    throw error
  }
  // Basic credentials are reversible; they are stored only on request, and only for this browser tab.
  if (remember) sessionStorage.setItem(KEY, JSON.stringify({ email, token }))
}

/** /health answers 503 with a body when something is down, so that status is accepted too. */
export const health = () => http.get<Health>('/health', { validateStatus: (s) => s === 200 || s === 503 }).then((r) => r.data)
