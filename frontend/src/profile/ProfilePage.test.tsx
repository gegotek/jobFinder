import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { offerKeys } from '../api/queries.ts'
import { offerList, profileBody } from '../test/fixtures.ts'
import { renderApp } from '../test/render.tsx'
import { server } from '../test/server.ts'

function stubProfile(profile = profileBody()) {
  const puts: unknown[] = []
  server.use(
    http.get('/api/v1/profile', () => HttpResponse.json(profile)),
    http.put('/api/v1/profile', async ({ request }) => {
      const body = await request.json()
      puts.push(body)
      return HttpResponse.json({ profile: body, rescored: 14 })
    }),
  )
  return puts
}

test('the loaded profile fills every field and hides unknown seniority', async () => {
  stubProfile()
  renderApp('/profile')

  expect(await screen.findByLabelText('Required skills')).toHaveValue('c++\npython')
  expect(screen.getByLabelText('Nice skills')).toHaveValue('cmake\nlinux\ndocker')
  expect(screen.getByLabelText('Avoid skills')).toHaveValue('php')
  expect(screen.getByLabelText('Target roles')).toHaveValue(
    'tech lead\ntechnical lead\narchitect\nsoftware engineer',
  )
  expect(screen.getByLabelText('Locations')).toHaveValue('warszawa')
  expect(screen.getByLabelText('Excluded companies')).toHaveValue('')
  expect(screen.getByLabelText('Excluded keywords')).toHaveValue('embedded automotive')
  expect(screen.getByLabelText('Minimum salary')).toHaveValue('25000')
  expect(screen.getByLabelText('Preferred contract')).toHaveValue('b2b')
  expect(screen.getByLabelText('Remote OK')).toBeChecked()
  expect(screen.getByLabelText('Senior')).toBeChecked()
  expect(screen.getByLabelText('Lead')).toBeChecked()
  expect(screen.getByLabelText('Principal')).toBeChecked()
  expect(screen.queryByLabelText('Unknown seniority')).not.toBeInTheDocument()
  expect(screen.getByLabelText('Technology')).toHaveValue('35')
})

test('Save sends the full profile body', async () => {
  const user = userEvent.setup()
  const puts = stubProfile()
  renderApp('/profile')
  await screen.findByLabelText('Required skills')

  await user.click(screen.getByRole('button', { name: 'Save' }))

  await waitFor(() => {
    expect(puts).toEqual([profileBody()])
  })
})

test('the five weight inputs and the total sit in a Weights group', async () => {
  stubProfile()
  renderApp('/profile')
  await screen.findByLabelText('Required skills')

  const weights = screen.getByRole('group', { name: 'Weights' })
  expect(weights).toContainElement(screen.getByLabelText('Technology'))
  expect(weights).toContainElement(screen.getByLabelText('Role and seniority'))
  expect(weights).toContainElement(screen.getByLabelText('Salary'))
  expect(weights).toContainElement(screen.getByLabelText('Work mode'))
  expect(weights).toContainElement(screen.getByLabelText('Location'))
  expect(weights).toHaveTextContent('Total 100 / 100')
})

test('the live weight total updates after a weight changes', async () => {
  const user = userEvent.setup()
  stubProfile()
  renderApp('/profile')
  const location = await screen.findByLabelText('Location')

  await user.clear(location)
  await user.type(location, '0')

  expect(screen.getByText('Total 95 / 100')).toBeInTheDocument()
})

test('invalid salary, weight or total sends no request and marks the field', async () => {
  const user = userEvent.setup()
  const puts = stubProfile()
  renderApp('/profile')
  const salary = await screen.findByLabelText('Minimum salary')

  await user.clear(salary)
  await user.type(salary, '25000.5')
  await user.click(screen.getByRole('button', { name: 'Save' }))
  expect(puts).toEqual([])
  expect(salary).toHaveAttribute('aria-invalid', 'true')
  expect(salary).toHaveAttribute('aria-describedby')
  expect(screen.getByText('Enter a whole number of 0 or more')).toBeInTheDocument()

  await user.clear(salary)
  await user.type(salary, '25000')
  const technology = screen.getByLabelText('Technology')
  await user.clear(technology)
  await user.click(screen.getByRole('button', { name: 'Save' }))
  expect(puts).toEqual([])
  expect(technology).toHaveAttribute('aria-invalid', 'true')

  await user.type(technology, '35')
  const location = screen.getByLabelText('Location')
  await user.clear(location)
  await user.type(location, '0')
  await user.click(screen.getByRole('button', { name: 'Save' }))
  expect(puts).toEqual([])
  expect(screen.getByText('Weights must sum to 100 (now 95)')).toBeInTheDocument()
})

test('a normalized save response fills the form and shows the re-score count', async () => {
  const user = userEvent.setup()
  server.use(
    http.get('/api/v1/profile', () => HttpResponse.json(profileBody())),
    http.put('/api/v1/profile', () =>
      HttpResponse.json({
        profile: profileBody({
          required_skills: ['c++'],
          locations: ['warszawa'],
        }),
        rescored: 14,
      }),
    ),
  )
  renderApp('/profile')
  const skills = await screen.findByLabelText('Required skills')
  const locations = screen.getByLabelText('Locations')

  await user.clear(skills)
  await user.type(skills, 'cpp')
  await user.clear(locations)
  await user.type(locations, 'Warsaw')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  expect(await screen.findByText('Saved. 14 offers re-scored.')).toBeInTheDocument()
  expect(screen.getByLabelText('Required skills')).toHaveValue('c++')
  expect(screen.getByLabelText('Locations')).toHaveValue('warszawa')
})

test('a failed save after a successful one hides the Saved message', async () => {
  const user = userEvent.setup()
  stubProfile()
  renderApp('/profile')
  await screen.findByLabelText('Required skills')

  await user.click(screen.getByRole('button', { name: 'Save' }))
  expect(await screen.findByText('Saved. 14 offers re-scored.')).toBeInTheDocument()

  server.use(
    http.put('/api/v1/profile', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Unprocessable Entity',
          status: 422,
          detail: 'weights must sum to 100',
        },
        { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )
  await user.click(screen.getByRole('button', { name: 'Save' }))

  expect(await screen.findByText('weights must sum to 100')).toBeInTheDocument()
  expect(screen.queryByText('Saved. 14 offers re-scored.')).not.toBeInTheDocument()
})

test('a 422 shows its detail and keeps the edits', async () => {
  const user = userEvent.setup()
  stubProfile()
  server.use(
    http.put('/api/v1/profile', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Unprocessable Entity',
          status: 422,
          detail: 'weights must sum to 100',
        },
        { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )
  renderApp('/profile')
  const skills = await screen.findByLabelText('Required skills')
  await user.clear(skills)
  await user.type(skills, 'rust')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  expect(await screen.findByText('weights must sum to 100')).toBeInTheDocument()
  expect(screen.getByLabelText('Required skills')).toHaveValue('rust')
})

test('a refetch while typing keeps the profile edits', async () => {
  const user = userEvent.setup()
  stubProfile()
  const { queryClient } = renderApp('/profile')
  const skills = await screen.findByLabelText('Required skills')

  await user.clear(skills)
  await user.type(skills, 'rust')
  await queryClient.invalidateQueries()

  expect(screen.getByLabelText('Required skills')).toHaveValue('rust')
})

test('saving invalidates the offers list query', async () => {
  const user = userEvent.setup()
  stubProfile()
  const { queryClient } = renderApp('/profile')
  queryClient.setQueryData(offerKeys.list(''), offerList())
  await screen.findByLabelText('Required skills')

  await user.click(screen.getByRole('button', { name: 'Save' }))

  await waitFor(() => {
    expect(queryClient.getQueryState(offerKeys.list(''))?.isInvalidated).toBe(true)
  })
})

test('Save is disabled in flight and a double click sends one PUT', async () => {
  const user = userEvent.setup()
  let puts = 0
  let release: (() => void) | undefined
  const pending = new Promise<void>((resolve) => {
    release = resolve
  })
  server.use(
    http.get('/api/v1/profile', () => HttpResponse.json(profileBody())),
    http.put('/api/v1/profile', async ({ request }) => {
      puts += 1
      await pending
      return HttpResponse.json({ profile: await request.json(), rescored: 14 })
    }),
  )
  renderApp('/profile')
  const save = await screen.findByRole('button', { name: 'Save' })

  await user.dblClick(save)
  expect(save).toBeDisabled()
  expect(puts).toBe(1)

  release?.()
  expect(await screen.findByText('Saved. 14 offers re-scored.')).toBeInTheDocument()
})
