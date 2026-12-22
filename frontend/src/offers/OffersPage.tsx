import { useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router'

import { ApiError } from '../api/client.ts'
import { useOffers } from '../api/queries.ts'
import {
  DEFAULT_FILTERS,
  hasActiveFilters,
  parseFilters,
  writeFilters,
} from './filters.ts'
import { OfferFilters } from './OfferFilters.tsx'
import { OfferList } from './OfferList.tsx'

export function OffersPage() {
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = parseFilters(searchParams)
  const offers = useOffers(filters)
  const filtersActive = hasActiveFilters(filters)
  const [formKey, setFormKey] = useState(0)

  function applyChange(change: Parameters<typeof writeFilters>[1]) {
    setSearchParams(writeFilters(searchParams, change))
  }

  function clearFilters() {
    setFormKey((key) => key + 1)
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
      aria-labelledby="offers-heading"
      aria-busy={offers.isFetching}
    >
      <h2 id="offers-heading" className="text-2xl font-medium">
        Offers
      </h2>
      <OfferFilters
        key={formKey}
        filters={filters}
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
              No offers yet. <Link to="/sync">Sync</Link> to import offers.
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
          {data.items.length > 0 ? <OfferList items={data.items} /> : null}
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
    </section>
  )
}
