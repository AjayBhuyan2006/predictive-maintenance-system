import { createContext, useContext, useState, type ReactNode } from 'react'
import * as auth from '../services/auth'
import { onUnauthorized } from '../services/http'

interface Auth { email: string | null; signIn: (e: string, p: string, remember: boolean) => Promise<void>; signOut: () => void }
const Context = createContext<Auth>(null!)
export const useAuth = () => useContext(Context)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [email, setEmail] = useState(auth.restoreSession)
  const signOut = () => { auth.logout(); setEmail(null) }
  const signIn = async (e: string, p: string, remember: boolean) => { await auth.login(e, p, remember); setEmail(e) }

  onUnauthorized(() => {
    // Only a signed-in user can have a session "end"; a wrong password at login is handled by the form.
    if (!email) return
    signOut()
    sessionStorage.setItem('pm.expired', '1')
  })

  return <Context.Provider value={{ email, signIn, signOut }}>{children}</Context.Provider>
}
