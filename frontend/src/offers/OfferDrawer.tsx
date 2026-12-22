import { useEffect, useRef } from 'react'

import { ApiError } from '../api/client.ts'
import { useOffer } from '../api/queries.ts'
import type { CriterionOut, DuplicateOut, OfferDetail } from '../api/types.ts'
import { formatDate, formatSalary } from '../format.ts'
import { StateForm } from './StateForm.tsx'

const CRITERION_LABELS: Record<string, string> = {
  technology: 'Technology',
  role_seniority: 'Role and seniority',
  salary: 'Salary',
  work_mode: 'Work mode',
  location: 'Location',
}

export function OfferDrawer({
  offerId,
  onClose,
  onOpen,
}: {
  offerId: number
  onClose: () => void
  onOpen: (id: number) => void
}) {
  const panelRef = useRef<HTMLElement>(null)
  const detail = useOffer(offerId)
  const title = detail.data?.title ?? 'Offer details'
  const titleId = 'offer-drawer-title'

  useEffect(() => {
    panelRef.current?.focus()
  }, [offerId])

  return (
    <aside
      ref={panelRef}
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      tabIndex={-1}
      className="fixed inset-y-0 right-0 flex w-full max-w-xl flex-col gap-3 overflow-y-auto bg-white p-4 shadow-xl"
      onKeyDown={(event) => {
        if (event.key !== 'Escape') {
          return
        }
        if (event.target instanceof HTMLTextAreaElement) {
          return
        }
        onClose()
      }}
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 id={titleId} className="text-xl font-medium">
            {title}
          </h2>
          {detail.data ? <p>{detail.data.company}</p> : null}
        </div>
        <button type="button" onClick={onClose}>
          Close
        </button>
      </div>
      {detail.isPending ? <p>Loading offer…</p> : null}
      {detail.isError ? (
        <p>{detail.error instanceof ApiError ? detail.error.detail : 'API unavailable'}</p>
      ) : null}
      {detail.data ? <OfferDetailBody offer={detail.data} onOpen={onOpen} /> : null}
    </aside>
  )
}

function OfferDetailBody({
  offer,
  onOpen,
}: {
  offer: OfferDetail
  onOpen: (id: number) => void
}) {
  return (
    <>
      <p>
        Score of this offer: {offer.score.total}
        {offer.live ? '' : ' · expired'}
      </p>
      <p>
        {offer.seniority} · {offer.work_mode}
        {offer.locations.length > 0 ? ` · ${offer.locations.join(', ')}` : ''}
      </p>
      <p>{formatSalary(offer.salaries)}</p>
      <p>
        {offer.skills
          .map((skill) => `${skill.name} (${skill.level === 'required' ? 'required' : 'nice to have'})`)
          .join(', ')}
      </p>
      <p>
        {offer.published_at === null ? 'No published date' : formatDate(offer.published_at)} · first
        seen {formatDate(offer.first_seen_at)} · last seen {formatDate(offer.last_seen_at)} ·{' '}
        {offer.source}
      </p>
      {isHttpUrl(offer.url) ? (
        <p>
          <a href={offer.url} target="_blank" rel="noreferrer">
            Open on {offer.source}
          </a>
        </p>
      ) : null}
      <ScoreBreakdown breakdown={offer.score.breakdown} />
      <StateForm key={offer.id} offerId={offer.id} status={offer.status} note={offer.note} />
      <p className="whitespace-pre-line">
        {offer.description === null ? 'No description' : offer.description}
      </p>
      <DuplicateList duplicates={offer.duplicates} onOpen={onOpen} />
    </>
  )
}

function ScoreBreakdown({ breakdown }: { breakdown: CriterionOut[] }) {
  const exclusion = breakdown.length === 1 && breakdown[0]?.criterion === 'exclusion'
  if (exclusion && breakdown[0]) {
    return (
      <div>
        <p>Excluded</p>
        <p>{breakdown[0].reason}</p>
      </div>
    )
  }

  return (
    <table>
      <thead>
        <tr>
          <th>Criterion</th>
          <th>Points</th>
          <th>Reason</th>
        </tr>
      </thead>
      <tbody>
        {breakdown.map((entry) => (
          <tr key={entry.criterion}>
            <td>{CRITERION_LABELS[entry.criterion] ?? entry.criterion}</td>
            <td>
              {entry.points.toFixed(2)} / {entry.max}
            </td>
            <td>{entry.reason}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function DuplicateList({
  duplicates,
  onOpen,
}: {
  duplicates: DuplicateOut[]
  onOpen: (id: number) => void
}) {
  if (duplicates.length === 0) {
    return <p>None</p>
  }

  return (
    <ul>
      {duplicates.map((duplicate) => (
        <li key={duplicate.id}>
          <span>{duplicate.source}</span>
          {isHttpUrl(duplicate.url) ? (
            <a href={duplicate.url} target="_blank" rel="noreferrer">
              Open on {duplicate.source}
            </a>
          ) : null}
          <button type="button" onClick={() => onOpen(duplicate.id)}>
            Open duplicate from {duplicate.source}
          </button>
        </li>
      ))}
    </ul>
  )
}

function isHttpUrl(url: string): boolean {
  return url.startsWith('http://') || url.startsWith('https://')
}
