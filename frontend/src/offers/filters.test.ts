import { expect, test } from 'vitest'

import { parseFilters, toApiQuery, writeFilters } from './filters.ts'

test('every filter field survives a URL round trip', () => {
  const written = writeFilters(new URLSearchParams(), {
    q: 'python',
    skills: 'c++,python',
    seniority: ['senior', 'lead'],
    work_mode: ['remote', 'hybrid'],
    location: 'warszawa',
    contract: 'employment',
    salary_min: 25000,
    source: 'jjit_mcp,sample',
    min_score: 60,
    status: ['saved', 'none'],
    include_inactive: true,
    sort: 'salary',
  })
  const paged = writeFilters(written, { page: 3 })

  expect(parseFilters(paged)).toEqual({
    q: 'python',
    skills: 'c++,python',
    seniority: ['senior', 'lead'],
    work_mode: ['remote', 'hybrid'],
    location: 'warszawa',
    contract: 'employment',
    salary_min: 25000,
    source: 'jjit_mcp,sample',
    min_score: 60,
    status: ['saved', 'none'],
    include_inactive: true,
    sort: 'salary',
    page: 3,
  })
  expect(toApiQuery(parseFilters(paged))).toContain('q=python')
})

test('default filters give an empty query string', () => {
  const defaults = parseFilters(new URLSearchParams())

  expect(writeFilters(new URLSearchParams(), {}).toString()).toBe('')
  expect(toApiQuery(defaults)).toBe('')
})

test.each([
  ['min_score=abc', { min_score: null }],
  ['min_score=500', { min_score: null }],
  ['sort=foo', { sort: '-score' }],
  ['page=0', { page: 1 }],
  ['seniority=boss', { seniority: [] }],
  ['work_mode=underwater', { work_mode: [] }],
  ['status=maybe', { status: [] }],
  ['contract=mandate', { contract: null }],
  ['page=2000000', { page: 1 }],
  ['salary_min=100000000000000000000', { salary_min: null }],
  ['salary_min=25000.5', { salary_min: null }],
] as const)('ignores invalid URL value %s', (query, expected) => {
  expect(parseFilters(new URLSearchParams(query))).toMatchObject(expected)
})

test('oversized page and salary_min stay out of the API query', () => {
  expect(toApiQuery(parseFilters(new URLSearchParams('page=2000000')))).toBe('')
  expect(toApiQuery(parseFilters(new URLSearchParams('salary_min=100000000000000000000')))).toBe(
    '',
  )
})

test('changing a filter on a later page resets page to 1', () => {
  const current = new URLSearchParams('q=python&page=3')
  const written = writeFilters(current, { min_score: 60 })

  expect(written.get('page')).toBeNull()
  expect(written.get('q')).toBe('python')
  expect(written.get('min_score')).toBe('60')
})

test('changing only the page keeps the other filters', () => {
  const current = new URLSearchParams('q=python&page=2')
  const written = writeFilters(current, { page: 3 })

  expect(written.get('page')).toBe('3')
  expect(written.get('q')).toBe('python')
})

test('writeFilters keeps unrelated params', () => {
  const current = new URLSearchParams('offer=12&q=python')
  const written = writeFilters(current, { min_score: 40 })

  expect(written.get('offer')).toBe('12')
  expect(written.get('min_score')).toBe('40')
})

test('c++ survives the round trip and is encoded as c%2B%2B', () => {
  const written = writeFilters(new URLSearchParams(), { skills: 'c++' })

  expect(written.toString()).toContain('c%2B%2B')
  expect(parseFilters(written).skills).toBe('c++')
  expect(toApiQuery(parseFilters(written))).toContain('c%2B%2B')
})
