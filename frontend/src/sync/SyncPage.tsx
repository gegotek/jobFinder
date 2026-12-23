import { useState } from 'react'

import { ApiError } from '../api/client.ts'
import { useProviders, useRunSync, useSyncRuns } from '../api/queries.ts'
import type { ProviderOut, RecordErrorOut, SyncRunOut } from '../api/types.ts'
import { formatDateTime } from '../format.ts'

export function SyncPage() {
  const providers = useProviders()
  const [page, setPage] = useState(1)
  const history = useSyncRuns(page)

  return (
    <section className="flex flex-col gap-6">
      <h2 className="text-2xl font-medium">Sync</h2>
      {providers.isPending ? <p>Loading providers…</p> : null}
      {providers.isError ? (
        <p>{providers.error instanceof ApiError ? providers.error.detail : 'API unavailable'}</p>
      ) : null}
      {providers.data ? (
        <SyncForm providers={providers.data} onRunComplete={() => setPage(1)} />
      ) : null}
      <History page={page} onPage={setPage} history={history} />
    </section>
  )
}

function SyncForm({
  providers,
  onRunComplete,
}: {
  providers: ProviderOut[]
  onRunComplete: () => void
}) {
  const [providerName, setProviderName] = useState(providers[0]?.name ?? '')
  const [options, setOptions] = useState<Record<string, string>>({})
  const [optionErrors, setOptionErrors] = useState<Record<string, string>>({})
  const [result, setResult] = useState<SyncRunOut | null>(null)
  const [runError, setRunError] = useState<string | null>(null)
  const runSync = useRunSync()
  const selected = providers.find((item) => item.name === providerName) ?? providers[0]

  function selectProvider(name: string) {
    setProviderName(name)
    setOptions({})
    setOptionErrors({})
  }

  async function run() {
    if (!selected) {
      return
    }
    const nextErrors: Record<string, string> = {}
    const nextOptions: Record<string, string> = {}
    for (const option of selected.options) {
      const value = (options[option] ?? '').trim()
      if (value === '') {
        nextErrors[option] = 'Required'
      } else {
        nextOptions[option] = value
      }
    }
    if (Object.keys(nextErrors).length > 0) {
      setOptionErrors(nextErrors)
      setResult(null)
      setRunError(null)
      return
    }
    setOptionErrors({})
    setRunError(null)
    try {
      const response = await runSync.mutateAsync({
        provider: selected.name,
        options: nextOptions,
      })
      setResult(response)
      onRunComplete()
    } catch (error) {
      setResult(null)
      setRunError(error instanceof ApiError ? error.detail : 'API unavailable')
    }
  }

  if (!selected) {
    return <p>No providers available.</p>
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        void run()
      }}
    >
      <label className="flex flex-col gap-1">
        Provider
        <select
          value={selected.name}
          onChange={(event) => selectProvider(event.target.value)}
        >
          {providers.map((item) => (
            <option key={item.name} value={item.name}>
              {item.name}
            </option>
          ))}
        </select>
      </label>
      {selected.options.map((option) => (
        <div key={option} className="flex flex-col gap-1">
          <label className="flex flex-col gap-1">
            {option}
            <input
              value={options[option] ?? ''}
              aria-invalid={optionErrors[option] !== undefined}
              aria-describedby={optionErrors[option] ? `${option}-error` : undefined}
              onChange={(event) =>
                setOptions((current) => ({ ...current, [option]: event.target.value }))
              }
            />
          </label>
          {option === 'file' ? <p>File name inside the import directory</p> : null}
          {optionErrors[option] ? <p id={`${option}-error`}>{optionErrors[option]}</p> : null}
        </div>
      ))}
      <button type="submit" disabled={runSync.isPending}>
        Run
      </button>
      {result ? <RunResult run={result} /> : null}
      {runError ? <p>{runError}</p> : null}
    </form>
  )
}

function RunResult({ run }: { run: SyncRunOut }) {
  if (run.status === 'failed') {
    return (
      <div className="flex flex-col gap-1">
        <p>Sync failed. Stored offers did not change.</p>
        <ErrorList errors={run.errors} />
      </div>
    )
  }
  return (
    <div className="flex flex-col gap-1">
      <p>Sync succeeded</p>
      <Counts run={run} />
      <p>Sources: {run.sources.join(', ') || '—'}</p>
    </div>
  )
}

function History({
  page,
  onPage,
  history,
}: {
  page: number
  onPage: (page: number) => void
  history: ReturnType<typeof useSyncRuns>
}) {
  const data = history.data
  const lastPage = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1

  return (
    <section className="flex flex-col gap-3" aria-labelledby="sync-history-heading">
      <h3 id="sync-history-heading" className="text-xl font-medium">
        History
      </h3>
      {history.isPending ? <p>Loading history…</p> : null}
      {history.isError ? (
        <p>{history.error instanceof ApiError ? history.error.detail : 'API unavailable'}</p>
      ) : null}
      {data && data.items.length === 0 ? <p>No sync runs yet.</p> : null}
      {data && data.items.length > 0 ? (
        <ul className="flex flex-col gap-3">
          {data.items.map((run) => (
            <li key={run.id} className="flex flex-col gap-1 border-b border-neutral-200 pb-3">
              <p>
                #{run.id} {run.status} · {run.provider}
              </p>
              <p>Sources: {run.sources.join(', ') || '—'}</p>
              <Counts run={run} />
              <p>
                Started {formatDateTime(run.started_at)} · Finished{' '}
                {run.finished_at === null ? 'not finished' : formatDateTime(run.finished_at)}
              </p>
              {run.errors.length > 0 ? (
                <details>
                  <summary>{run.errors.length} errors</summary>
                  <ErrorList errors={run.errors} />
                </details>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {data ? (
        <div className="flex gap-2">
          <button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Previous
          </button>
          <button type="button" disabled={page >= lastPage} onClick={() => onPage(page + 1)}>
            Next
          </button>
        </div>
      ) : null}
    </section>
  )
}

function Counts({ run }: { run: SyncRunOut }) {
  return (
    <p>
      fetched {run.fetched}, created {run.created}, updated {run.updated}, unchanged{' '}
      {run.unchanged}, deactivated {run.deactivated}
    </p>
  )
}

function ErrorList({ errors }: { errors: RecordErrorOut[] }) {
  return (
    <ul>
      {errors.map((item, index) => (
        <li key={`${item.source}-${item.external_id}-${index}`}>
          {formatError(item)}
        </li>
      ))}
    </ul>
  )
}

function formatError(item: RecordErrorOut): string {
  return `${item.source ?? '—'} / ${item.external_id ?? '—'}: ${item.error}`
}
