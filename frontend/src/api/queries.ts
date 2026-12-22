import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { toApiQuery, type OfferFilters } from '../offers/filters.ts'
import { request } from './client.ts'
import type { OfferList } from './types.ts'

export const offerKeys = {
  all: ['offers'] as const,
  list: (query: string) => ['offers', 'list', query] as const,
}

export function useOffers(filters: OfferFilters) {
  const query = toApiQuery(filters)
  const path = query === '' ? '/offers' : `/offers?${query}`

  return useQuery({
    queryKey: offerKeys.list(query),
    queryFn: ({ signal }) => request<OfferList>(path, { signal }),
    placeholderData: keepPreviousData,
  })
}
