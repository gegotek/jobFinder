import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { toApiQuery, type OfferFilters } from '../offers/filters.ts'
import { ApiError, request } from './client.ts'
import type {
  OfferDetail,
  OfferList,
  OfferStatus,
  ProfileBody,
  ProfileUpdateOut,
  ProviderOut,
  StateOut,
  SyncRequest,
  SyncRunList,
  SyncRunOut,
} from './types.ts'

export const profileKeys = {
  all: ['profile'] as const,
}

export const syncRunKeys = {
  all: ['sync-runs'] as const,
  list: (page: number) => ['sync-runs', page] as const,
}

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

export function useProfile() {
  return useQuery({
    queryKey: profileKeys.all,
    queryFn: ({ signal }) => request<ProfileBody>('/profile', { signal }),
    gcTime: 0,
  })
}

export function useUpdateProfile() {
  const queryClient = useQueryClient()
  return useMutation<ProfileUpdateOut, ApiError, ProfileBody>({
    mutationFn: (body) => request<ProfileUpdateOut>('/profile', { method: 'PUT', body }),
    onSuccess: (result) => {
      queryClient.setQueryData(profileKeys.all, result.profile)
      void queryClient.invalidateQueries({ queryKey: offerKeys.all })
    },
  })
}

export function useProviders() {
  return useQuery({
    queryKey: ['providers'],
    queryFn: ({ signal }) => request<ProviderOut[]>('/providers', { signal }),
  })
}

export function useRunSync() {
  const queryClient = useQueryClient()
  return useMutation<SyncRunOut, ApiError, SyncRequest>({
    mutationFn: (body) => request<SyncRunOut>('/sync', { method: 'POST', body }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: offerKeys.all })
      void queryClient.invalidateQueries({ queryKey: syncRunKeys.all })
      void queryClient.invalidateQueries({ queryKey: profileKeys.all })
    },
  })
}

export function useSyncRuns(page: number) {
  return useQuery({
    queryKey: syncRunKeys.list(page),
    queryFn: ({ signal }) =>
      request<SyncRunList>(`/sync-runs?page=${page}&page_size=25`, { signal }),
    placeholderData: keepPreviousData,
  })
}
