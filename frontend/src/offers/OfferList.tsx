import type { OfferItem } from '../api/types.ts'
import { formatDate, formatSalary } from '../format.ts'

export function OfferList({ items }: { items: OfferItem[] }) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map((offer) => (
        <li key={offer.id} className="rounded border border-slate-200 p-4">
          <OfferRow offer={offer} />
        </li>
      ))}
    </ul>
  )
}

function OfferRow({ offer }: { offer: OfferItem }) {
  const title = isHttpUrl(offer.url) ? (
    <a href={offer.url} target="_blank" rel="noreferrer">
      {offer.title}
    </a>
  ) : (
    offer.title
  )

  return (
    <article className="flex flex-col gap-1">
      <div className="flex flex-wrap items-baseline gap-2">
        <span className="rounded bg-slate-900 px-2 py-0.5 text-sm text-white">{offer.score}</span>
        <h3 className="text-lg font-medium">{title}</h3>
        {offer.live ? null : <span>expired</span>}
      </div>
      <p>{offer.company}</p>
      <p>
        {offer.seniority} · {offer.work_mode}
        {offer.locations.length > 0 ? ` · ${offer.locations.join(', ')}` : ''}
      </p>
      <p>{formatSalary(offer.salaries)}</p>
      <p>{offer.skills.map((skill) => skill.name).join(', ')}</p>
      <p>
        {offer.published_at === null ? 'No published date' : formatDate(offer.published_at)} ·{' '}
        {offer.source} · {offer.status ?? 'none'}
      </p>
      {offer.duplicate_count > 0 ? <p>+{offer.duplicate_count} duplicates</p> : null}
    </article>
  )
}

function isHttpUrl(url: string): boolean {
  return url.startsWith('http://') || url.startsWith('https://')
}
