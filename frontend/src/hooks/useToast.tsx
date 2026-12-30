import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'

type Toast = (message: string, kind?: 'success' | 'error') => void
const Context = createContext<Toast>(() => {})
export const useToast = () => useContext(Context)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; message: string; kind: string }[]>([])
  const notify = useCallback<Toast>((message, kind = 'success') => {
    const id = Date.now() + Math.random()
    setItems((list) => [...list, { id, message, kind }])
    setTimeout(() => setItems((list) => list.filter((t) => t.id !== id)), 6000)
  }, [])
  return (
    <Context.Provider value={notify}>
      {children}
      <div aria-live="polite" className="fixed right-4 bottom-4 z-50 flex max-w-sm flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} className={`rounded-md px-4 py-3 text-sm text-white shadow-lg ${t.kind === 'error' ? 'bg-red-700' : 'bg-emerald-700'}`}>{t.message}</div>
        ))}
      </div>
    </Context.Provider>
  )
}
