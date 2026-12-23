import { expect, test } from 'vitest'

import { formatDate, formatDateTime, formatSalary } from './format.ts'

test('a salary range is shown with the contract and monthly PLN amounts', () => {
  expect(
    formatSalary([{ contract: 'b2b', min_pln_month: 28000, max_pln_month: 35000 }]),
  ).toBe('b2b 28,000–35,000 PLN/month')
})

test('a salary with only a minimum starts with from', () => {
  expect(formatSalary([{ contract: 'b2b', min_pln_month: 28000, max_pln_month: null }])).toBe(
    'b2b from 28,000 PLN/month',
  )
})

test('a salary with only a maximum starts with up to', () => {
  expect(formatSalary([{ contract: 'employment', min_pln_month: null, max_pln_month: 30000 }])).toBe(
    'employment up to 30,000 PLN/month',
  )
})

test('a salary with neither amount is hidden', () => {
  expect(formatSalary([{ contract: 'b2b', min_pln_month: null, max_pln_month: null }])).toBe(
    'b2b: salary hidden',
  )
})

test('an empty salary list is No salary', () => {
  expect(formatSalary([])).toBe('No salary')
})

test('a published date uses the en-GB medium format', () => {
  expect(formatDate('2026-12-01T09:00:00Z')).toBe('1 Dec 2026')
})

test('a timestamp uses the en-GB medium date and short time', () => {
  const value = '2026-12-13T09:00:00Z'
  expect(formatDateTime(value)).toBe(
    new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' }).format(
      new Date(value),
    ),
  )
})
