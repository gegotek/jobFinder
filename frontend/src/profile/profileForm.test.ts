import { expect, test } from 'vitest'

import { profileBody } from '../test/fixtures.ts'
import { toBody, toForm, weightsTotal } from './profileForm.ts'

test('toBody of toForm returns the same profile', () => {
  const profile = profileBody()
  expect(toBody(toForm(profile))).toEqual({ ok: true, body: profile })
})

test('company names with commas stay one entry and blank lines are dropped', () => {
  const form = toForm(profileBody())
  form.excluded_companies = ' Foo, Inc. \n\n  \nBar Ltd'

  const result = toBody(form)
  expect(result.ok).toBe(true)
  if (result.ok) {
    expect(result.body.excluded_companies).toEqual(['Foo, Inc.', 'Bar Ltd'])
  }
})

test('minimum salary blank becomes null, 0 stays 0, and invalid values error', () => {
  const form = toForm(profileBody())

  form.min_salary_pln_month = ''
  expect(toBody(form)).toMatchObject({ ok: true, body: { min_salary_pln_month: null } })

  form.min_salary_pln_month = '0'
  expect(toBody(form)).toMatchObject({ ok: true, body: { min_salary_pln_month: 0 } })

  for (const value of ['25000.5', '-1', 'abc']) {
    form.min_salary_pln_month = value
    expect(toBody(form)).toEqual({
      ok: false,
      errors: { min_salary_pln_month: 'Enter a whole number of 0 or more' },
    })
  }
})

test('invalid weights get a field error and a short total is reported', () => {
  const form = toForm(profileBody())

  form.weights.technology = ''
  expect(toBody(form)).toMatchObject({
    ok: false,
    errors: { technology: 'Enter a whole number of 0 or more' },
  })

  form.weights.technology = '-5'
  expect(toBody(form)).toMatchObject({
    ok: false,
    errors: { technology: 'Enter a whole number of 0 or more' },
  })

  form.weights.technology = '1.5'
  expect(toBody(form)).toMatchObject({
    ok: false,
    errors: { technology: 'Enter a whole number of 0 or more' },
  })

  form.weights = {
    technology: '35',
    role_seniority: '25',
    salary: '20',
    work_mode: '15',
    location: '0',
  }
  expect(toBody(form)).toEqual({
    ok: false,
    errors: { weights_total: 'Weights must sum to 100 (now 95)' },
  })
})

test('weightsTotal is null while a weight is invalid', () => {
  const form = toForm(profileBody())
  form.weights.salary = ''
  expect(weightsTotal(form)).toBeNull()
})
