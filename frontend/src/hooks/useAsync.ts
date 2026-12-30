import { useCallback, useEffect, useState, type DependencyList } from 'react'
import { toApiError } from '../services/http'

/** Loads data when `deps` change, ignoring answers that arrive after a newer request started. */
export function useAsync<T>(load: () => Promise<T>, deps: DependencyList) {
  const [state, setState] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true })
  const [version, setVersion] = useState(0)
  useEffect(() => {
    let current = true
    setState((s) => ({ data: s.data, loading: true }))
    load().then(
      (data) => current && setState({ data, loading: false }),
      (error) => current && setState({ error: toApiError(error).message, loading: false }),
    )
    return () => { current = false }
  }, [...deps, version])
  return { ...state, reload: useCallback(() => setVersion((v) => v + 1), []) }
}
