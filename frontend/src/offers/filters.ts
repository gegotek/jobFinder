import type { OfferSort, OfferStatus, Seniority, WorkMode } from '../api/types.ts'

export type OfferFilters = {
  q: string
  skills: string
  seniority: Seniority[]
  work_mode: WorkMode[]
  location: string
  contract: 'b2b' | 'employment' | null
  salary_min: number | null
  source: string
  min_score: number | null
  status: (OfferStatus | 'none')[]
  include_inactive: boolean
  sort: OfferSort
  page: number
}

export const DEFAULT_FILTERS: OfferFilters = {
  q: '',
  skills: '',
  seniority: [],
  work_mode: [],
  location: '',
  contract: null,
  salary_min: null,
  source: '',
  min_score: null,
  status: [],
  include_inactive: false,
  sort: '-score',
  page: 1,
}

export const SENIORITY_OPTIONS: { value: Seniority; label: string }[] = [
  { value: 'intern', label: 'Intern' },
  { value: 'junior', label: 'Junior' },
  { value: 'mid', label: 'Mid' },
  { value: 'senior', label: 'Senior' },
  { value: 'lead', label: 'Lead' },
  { value: 'principal', label: 'Principal' },
  { value: 'unknown', label: 'Unknown seniority' },
]

export const WORK_MODE_OPTIONS: { value: WorkMode; label: string }[] = [
  { value: 'remote', label: 'Remote' },
  { value: 'hybrid', label: 'Hybrid' },
  { value: 'onsite', label: 'On-site' },
  { value: 'unknown', label: 'Unknown work mode' },
]

export const STATUS_OPTIONS: { value: OfferStatus | 'none'; label: string }[] = [
  { value: 'saved', label: 'Saved' },
  { value: 'applied', label: 'Applied' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'hidden', label: 'Hidden' },
  { value: 'none', label: 'No status' },
]

export const SORT_OPTIONS: { value: OfferSort; label: string }[] = [
  { value: '-score', label: 'Score high to low' },
  { value: 'score', label: 'Score low to high' },
  { value: '-published_at', label: 'Newest first' },
  { value: 'published_at', label: 'Oldest first' },
  { value: '-salary', label: 'Salary high to low' },
  { value: 'salary', label: 'Salary low to high' },
]

const SENIORITY = SENIORITY_OPTIONS.map((option) => option.value)
const WORK_MODE = WORK_MODE_OPTIONS.map((option) => option.value)
const STATUS = STATUS_OPTIONS.map((option) => option.value)
const SORT = SORT_OPTIONS.map((option) => option.value)

export function parseFilters(params: URLSearchParams): OfferFilters {
  return {
    q: params.get('q') ?? '',
    skills: params.get('skills') ?? '',
    seniority: parseEnumList(params.get('seniority'), SENIORITY),
    work_mode: parseEnumList(params.get('work_mode'), WORK_MODE),
    location: params.get('location') ?? '',
    contract: parseContract(params.get('contract')),
    salary_min: parsedNumber(parseSalaryMinDraft(params.get('salary_min') ?? '')),
    source: params.get('source') ?? '',
    min_score: parsedNumber(parseMinScoreDraft(params.get('min_score') ?? '')),
    status: parseEnumList(params.get('status'), STATUS),
    include_inactive: params.get('include_inactive') === 'true',
    sort: parseSort(params.get('sort')),
    page: parsePage(params.get('page')),
  }
}

export function writeFilters(
  params: URLSearchParams,
  change: Partial<OfferFilters>,
): URLSearchParams {
  const next = parseFilters(params)
  const updated: OfferFilters = { ...next, ...change }
  const onlyPage = Object.keys(change).length === 1 && 'page' in change
  if (!onlyPage) {
    updated.page = 1
  }

  const written = new URLSearchParams(params)
  writeValue(written, 'q', updated.q, DEFAULT_FILTERS.q)
  writeValue(written, 'skills', updated.skills, DEFAULT_FILTERS.skills)
  writeValue(written, 'seniority', updated.seniority.join(','), '')
  writeValue(written, 'work_mode', updated.work_mode.join(','), '')
  writeValue(written, 'location', updated.location, DEFAULT_FILTERS.location)
  writeValue(written, 'contract', updated.contract ?? '', '')
  writeValue(
    written,
    'salary_min',
    updated.salary_min === null ? '' : String(updated.salary_min),
    '',
  )
  writeValue(written, 'source', updated.source, DEFAULT_FILTERS.source)
  writeValue(written, 'min_score', updated.min_score === null ? '' : String(updated.min_score), '')
  writeValue(written, 'status', updated.status.join(','), '')
  writeValue(written, 'include_inactive', updated.include_inactive ? 'true' : '', '')
  writeValue(written, 'sort', updated.sort, DEFAULT_FILTERS.sort)
  writeValue(written, 'page', updated.page === 1 ? '' : String(updated.page), '')
  return written
}

export function toApiQuery(filters: OfferFilters): string {
  const params = new URLSearchParams()
  if (filters.q !== '') params.set('q', filters.q)
  if (filters.skills !== '') params.set('skills', filters.skills)
  if (filters.seniority.length > 0) params.set('seniority', filters.seniority.join(','))
  if (filters.work_mode.length > 0) params.set('work_mode', filters.work_mode.join(','))
  if (filters.location !== '') params.set('location', filters.location)
  if (filters.contract !== null) params.set('contract', filters.contract)
  if (filters.salary_min !== null) params.set('salary_min', String(filters.salary_min))
  if (filters.source !== '') params.set('source', filters.source)
  if (filters.min_score !== null) params.set('min_score', String(filters.min_score))
  if (filters.status.length > 0) params.set('status', filters.status.join(','))
  if (filters.include_inactive) params.set('include_inactive', 'true')
  if (filters.sort !== '-score') params.set('sort', filters.sort)
  if (filters.page !== 1) params.set('page', String(filters.page))
  return params.toString()
}

export function hasActiveFilters(filters: OfferFilters): boolean {
  return toApiQuery({ ...filters, sort: DEFAULT_FILTERS.sort, page: DEFAULT_FILTERS.page }) !== ''
}

export function parseOfferId(params: URLSearchParams): number | null {
  const raw = params.get('offer')
  if (raw === null || !/^\d+$/.test(raw)) {
    return null
  }
  const id = Number(raw)
  if (!Number.isSafeInteger(id) || id < 1) {
    return null
  }
  return id
}

function parseEnumList<T extends string>(value: string | null, allowed: readonly T[]): T[] {
  if (value === null || value === '') {
    return []
  }
  return value.split(',').filter((part): part is T => allowed.includes(part as T))
}

function parseContract(value: string | null): 'b2b' | 'employment' | null {
  if (value === 'b2b' || value === 'employment') {
    return value
  }
  return null
}

export type ParsedNumber = { ok: true; value: number | null } | { ok: false }

export function parseMinScoreDraft(draft: string): ParsedNumber {
  const trimmed = draft.trim()
  if (trimmed === '') {
    return { ok: true, value: null }
  }
  const score = parseOptionalInt(trimmed)
  if (score === null || score < 0 || score > 100) {
    return { ok: false }
  }
  return { ok: true, value: score }
}

export function parseSalaryMinDraft(draft: string): ParsedNumber {
  const trimmed = draft.trim()
  if (trimmed === '') {
    return { ok: true, value: null }
  }
  const amount = parseOptionalInt(trimmed)
  if (amount === null || amount < 0) {
    return { ok: false }
  }
  return { ok: true, value: amount }
}

function parsedNumber(parsed: ParsedNumber): number | null {
  return parsed.ok ? parsed.value : null
}

function parseOptionalInt(value: string | null): number | null {
  if (value === null || value === '') {
    return null
  }
  if (!/^-?\d+$/.test(value)) {
    return null
  }
  const parsed = Number(value)
  return Number.isSafeInteger(parsed) ? parsed : null
}

function parseSort(value: string | null): OfferSort {
  if (value !== null && SORT.includes(value as OfferSort)) {
    return value as OfferSort
  }
  return '-score'
}

function parsePage(value: string | null): number {
  if (value === null || value === '') {
    return 1
  }
  if (!/^\d+$/.test(value)) {
    return 1
  }
  const page = Number(value)
  if (!Number.isSafeInteger(page) || page < 1 || page > 1_000_000) {
    return 1
  }
  return page
}

function writeValue(params: URLSearchParams, key: string, value: string, defaultValue: string) {
  if (value === defaultValue) {
    params.delete(key)
    return
  }
  params.set(key, value)
}
