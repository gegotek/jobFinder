import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { toApiQuery, type OfferFilters } from '../offers/filters.ts'
import { ApiError, request } from './client.ts'
import type { OfferDetail, OfferList, OfferStatus, StateOut } from './types.ts'

export const offerKeys = {
  all: ['offers'] as const,
  list: (query: string) => ['offers', 'list', query] as const,
  detail: (id: number) => ['offers', 'detail', id] as const,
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

export function useOffer(id: number | null) {
  return useQuery({
    queryKey: offerKeys.detail(id ?? 0),
    queryFn: ({ signal }) => request<OfferDetail>(`/offers/${id}`, { signal }),
    enabled: id !== null,
    gcTime: 0,
  })
}

export function useSetOfferState() {
  const queryClient = useQueryClient()
  return useMutation<
    StateOut,
    ApiError,
    { id: number; status: OfferStatus; note: string | null }
  >({
    mutationFn: ({ id, status, note }) =>
      request<StateOut>(`/offers/${id}/state`, { method: 'PUT', body: { status, note } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: offerKeys.all }),
  })
}

export function useClearOfferState() {
  const queryClient = useQueryClient()
  return useMutation<void, ApiError, number>({
    mutationFn: (id) => request<void>(`/offers/${id}/state`, { method: 'DELETE' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: offerKeys.all }),
  })
}
