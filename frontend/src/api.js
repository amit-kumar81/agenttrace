// Talks to the backend. Every request carries the project key.

import { useCallback, useEffect, useState } from 'react'

const STORAGE = 'agenttrace_key'

export const getKey = () => localStorage.getItem(STORAGE)
export const saveKey = (key) => localStorage.setItem(STORAGE, key)
export const forgetKey = () => localStorage.removeItem(STORAGE)

export async function api(method, path, body, key = getKey()) {
  let response
  try {
    response = await fetch(path, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(key && { Authorization: `Bearer ${key}` }),
      },
      body: body && JSON.stringify(body),
    })
  } catch {
    throw new Error("Can't reach the AgentTrace backend. Is it running?")
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const error = new Error(
      typeof data?.detail === 'string' ? data.detail : `The request failed (${response.status})`,
    )
    error.status = response.status
    throw error
  }
  return data
}

// Loads data when a page opens, and again when reload() is called.
export function useLoad(path) {
  const [state, setState] = useState({})
  const [count, setCount] = useState(0)

  useEffect(() => {
    let current = true // false once the page has moved on, so late answers are ignored
    api('GET', path).then(
      (data) => current && setState({ path, data }),
      (error) => current && setState({ path, error }),
    )
    return () => {
      current = false
    }
  }, [path, count])

  const reload = useCallback(() => setCount((value) => value + 1), [])
  // Don't show the previous page's data while the new page loads.
  return state.path === path ? { ...state, reload } : { reload }
}
