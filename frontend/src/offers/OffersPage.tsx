import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router'

import { ApiError } from '../api/client.ts'
import { useOffers } from '../api/queries.ts'
import {
  DEFAULT_FILTERS,
  hasActiveFilters,
  parseFilters,
  parseOfferId,
  writeFilters,
  type OfferFilters as OfferFilterValues,
} from './filters.ts'
import { OfferDrawer } from './OfferDrawer.tsx'
import { OfferFilters } from './OfferFilters.tsx'
import { OfferList } from './OfferList.tsx'

export type ListVariant = {
  heading: string
  fixed: Partial<OfferFilterValues>
  hidden: ('status' | 'include_inactive')[]
  emptyText: string
  showSyncLink: boolean
}

const OFFERS_VARIANT: ListVariant = {
  heading: 'Offers',
  fixed: {},
  hidden: [],
  emptyText: 'No offers yet.',
  showSyncLink: true,
}

export function OffersPage({ variant = OFFERS_VARIANT }: { variant?: ListVariant }) {
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = { ...parseFilters(searchParams), ...variant.fixed }
  const offers = useOffers(filters)
  const visibleFilters = { ...filters }
  if (variant.hidden.includes('status')) {
    visibleFilters.status = []
  }
  if (variant.hidden.includes('include_inactive')) {
    visibleFilters.include_inactive = false
  }
  const filtersActive = hasActiveFilters(visibleFilters)
  const [draftKey, setDraftKey] = useState(0)
  const offerId = parseOfferId(searchParams)
  const headingId = 'offers-heading'
  const previousOfferId = useRef<number | null>(null)

  useEffect(() => {
    if (offerId !== null) {
      previousOfferId.current = offerId
      return
    }
    const closingId = previousOfferId.current
    previousOfferId.current = null
    if (closingId === null) {
      return
    }
    const row = document.getElementById(`offer-row-${closingId}`)
    if (row) {
      row.focus()
      return
    }
    document.getElementById(headingId)?.focus()
  }, [offerId])

  function openOffer(id: number) {
    const next = new URLSearchParams(searchParams)
    next.set('offer', String(id))
    setSearchParams(next)
  }

  function closeOffer() {
    const next = new URLSearchParams(searchParams)
    next.delete('offer')
    setSearchParams(next)
  }

  function applyChange(change: Parameters<typeof writeFilters>[1]) {
    setSearchParams(writeFilters(searchParams, change))
  }

  function clearFilters() {
    setDraftKey((key) => key + 1)
    setSearchParams(writeFilters(searchParams, DEFAULT_FILTERS))
  }

  const data = offers.data
  const lastPage = data === undefined ? 1 : Math.max(1, Math.ceil(data.total / data.page_size))
  const emptyPage = data !== undefined && data.items.length === 0 && data.total > 0
  const noOffers = data !== undefined && data.total === 0
  const lastPageQuery = writeFilters(searchParams, { page: lastPage }).toString()
  const lastPageTo =
    lastPageQuery === '' ? location.pathname : `${location.pathname}?${lastPageQuery}`

  return (
    <section
      className="flex flex-col gap-4"
      aria-labelledby={headingId}
      aria-busy={offers.isFetching}
    >
      <h2 id={headingId} className="text-2xl font-medium" tabIndex={-1}>
        {variant.heading}
      </h2>
      <OfferFilters
        draftKey={draftKey}
        filters={filters}
        hidden={variant.hidden}
        onChange={applyChange}
        onClear={clearFilters}
      />
      {offers.isPending ? <p>Loading offers…</p> : null}
      {offers.isPlaceholderData ? <p>Updating…</p> : null}
      {offers.isError ? (
        <p>{offers.error instanceof ApiError ? offers.error.detail : 'API unavailable'}</p>
      ) : null}
      {data ? (
        <>
          <p>
            {data.total} offers · page {data.page} of {lastPage}
          </p>
          {emptyPage ? (
            <p>
              This page is past the last result. <Link to={lastPageTo}>Last page</Link>
            </p>
          ) : null}
          {noOffers && !filtersActive ? (
            <p>
              {variant.emptyText}
              {variant.showSyncLink ? (
                <>
                  {' '}
                  <Link to="/sync">Sync</Link> to import offers.
                </>
              ) : null}
            </p>
          ) : null}
          {noOffers && filtersActive ? (
            <p>
              No offers match these filters.{' '}
              <button type="button" onClick={clearFilters}>
                Clear filters
              </button>
            </p>
          ) : null}
          {data.items.length > 0 ? <OfferList items={data.items} onOpen={openOffer} /> : null}
          <nav className="flex gap-3" aria-label="Pagination">
            {filters.page > 1 ? (
              <button type="button" onClick={() => applyChange({ page: filters.page - 1 })}>
                Previous
              </button>
            ) : null}
            {filters.page < lastPage ? (
              <button type="button" onClick={() => applyChange({ page: filters.page + 1 })}>
                Next
              </button>
            ) : null}
          </nav>
        </>
      ) : null}
      {offerId === null ? null : (
        <OfferDrawer offerId={offerId} onClose={closeOffer} onOpen={openOffer} />
      )}
    </section>
  )
}
