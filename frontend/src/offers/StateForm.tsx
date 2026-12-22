import { useState } from 'react'

import { ApiError } from '../api/client.ts'
import { useClearOfferState, useSetOfferState } from '../api/queries.ts'
import type { OfferStatus } from '../api/types.ts'
import { STATUS_OPTIONS } from './filters.ts'

const STATUS_CHOICES = STATUS_OPTIONS.filter(
  (option): option is { value: OfferStatus; label: string } => option.value !== 'none',
)

export function StateForm({
  offerId,
  status,
  note,
}: {
  offerId: number
  status: OfferStatus | null
  note: string | null
}) {
  const [draftStatus, setDraftStatus] = useState<OfferStatus | ''>(status ?? '')
  const [draftNote, setDraftNote] = useState(note ?? '')
  const [message, setMessage] = useState<string | null>(null)
  const setState = useSetOfferState()
  const clearState = useClearOfferState()
  const busy = setState.isPending || clearState.isPending

  async function save() {
    if (draftStatus === '') {
      return
    }
    setMessage(null)
    try {
      await setState.mutateAsync({
        id: offerId,
        status: draftStatus,
        note: draftNote.trim() === '' ? null : draftNote,
      })
      setMessage('Saved.')
    } catch (error) {
      setMessage(error instanceof ApiError ? error.detail : 'API unavailable')
    }
  }

  async function clear() {
    setMessage(null)
    try {
      await clearState.mutateAsync(offerId)
      setDraftStatus('')
      setDraftNote('')
      setMessage('Cleared.')
    } catch (error) {
      setMessage(error instanceof ApiError ? error.detail : 'API unavailable')
    }
  }

  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
    >
      <label className="flex flex-col gap-1">
        Status
        <select
          value={draftStatus}
          onChange={(event) => setDraftStatus(event.target.value as OfferStatus | '')}
        >
          <option value="">Choose a status</option>
          {STATUS_CHOICES.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <label className="flex flex-col gap-1">
        Note
        <textarea value={draftNote} onChange={(event) => setDraftNote(event.target.value)} />
      </label>
      <div className="flex gap-2">
        <button type="submit" disabled={draftStatus === '' || busy}>
          Save
        </button>
        {status === null ? null : (
          <button type="button" onClick={() => void clear()} disabled={busy}>
            Clear status
          </button>
        )}
      </div>
      {message === null ? null : <p>{message}</p>}
    </form>
  )
}
