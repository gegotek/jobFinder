import { useEffect, useState } from 'react'

import { fetchHealth } from './api/health.ts'

export default function App() {
  const [status, setStatus] = useState<string | null>(null)
  const [unavailable, setUnavailable] = useState(false)

  useEffect(() => {
    let active = true
    fetchHealth()
      .then((body) => {
        if (active) {
          setStatus(body.status)
        }
      })
      .catch(() => {
        if (active) {
          setUnavailable(true)
        }
      })
    return () => {
      active = false
    }
  }, [])

  const message = unavailable
    ? 'API unavailable'
    : status === null
      ? 'Checking API…'
      : `API status: ${status}`

  return (
    <main className="mx-auto flex min-h-svh max-w-xl flex-col gap-4 px-6 py-10">
      <h1 className="text-3xl font-medium">JobFinder</h1>
      <p>{message}</p>
    </main>
  )
}
