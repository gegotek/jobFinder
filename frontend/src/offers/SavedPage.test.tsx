import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { offerDetail, offerItem, offerList } from '../test/fixtures.ts'
import { renderApp } from '../test/render.tsx'
import { server } from '../test/server.ts'

function captureSaved() {
  const requests: URL[] = []
  server.use(
    http.get('/api/v1/offers', ({ request }) => {
      requests.push(new URL(request.url))
      return HttpResponse.json(offerList())
    }),
  )
  return requests
}

test('Saved requests saved and applied offers including inactive ones', async () => {
  const requests = captureSaved()
  renderApp('/saved')

  expect(await screen.findByRole('heading', { name: 'Saved' })).toBeInTheDocument()
  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('status')).toBe('saved,applied')
  })
  expect(requests.at(-1)?.searchParams.get('include_inactive')).toBe('true')
})

test('Saved URL filters cannot override the fixed status and inactive flags', async () => {
  const requests = captureSaved()
  renderApp('/saved?status=hidden&include_inactive=false')

  await screen.findByRole('heading', { name: 'Saved' })
  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('status')).toBe('saved,applied')
  })
  expect(requests.at(-1)?.searchParams.get('include_inactive')).toBe('true')
})

test('Saved hides status and include-inactive controls that Offers still shows', async () => {
  captureSaved()
  renderApp('/saved')
  await screen.findByRole('heading', { name: 'Saved' })

  expect(screen.queryByRole('group', { name: 'Status' })).not.toBeInTheDocument()
  expect(screen.queryByLabelText('Include inactive')).not.toBeInTheDocument()

  renderApp('/')
  expect(await screen.findByRole('group', { name: 'Status' })).toBeInTheDocument()
  expect(screen.getByLabelText('Include inactive')).toBeInTheDocument()
})

test('an expired saved row is labelled expired', async () => {
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(offerList({ items: [offerItem({ live: false, status: 'saved' })] })),
    ),
  )
  renderApp('/saved')

  expect(await screen.findByText('expired')).toBeInTheDocument()
})

test('clearing a status on Saved removes the row after the refetch', async () => {
  const user = userEvent.setup()
  let items = [offerItem({ status: 'saved' })]
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(offerList({ items, total: items.length })),
    ),
    http.get('/api/v1/offers/:id', () =>
      HttpResponse.json(offerDetail({ status: 'saved', note: 'Sent CV' })),
    ),
    http.delete('/api/v1/offers/:id/state', () => {
      items = []
      return new HttpResponse(null, { status: 204 })
    }),
  )
  renderApp('/saved?offer=12')

  await user.click(await screen.findByRole('button', { name: 'Clear status' }))

  await waitFor(() => {
    expect(screen.queryByRole('button', { name: 'C++ Technical Lead' })).not.toBeInTheDocument()
  })
})

test('an empty Saved list shows the saved empty text', async () => {
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )
  renderApp('/saved')

  expect(await screen.findByText('No saved offers yet.')).toBeInTheDocument()
  expect(screen.queryByText(/no offers match/i)).not.toBeInTheDocument()
})

test('an empty Saved list without filters shows no Sync link in the page', async () => {
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )
  renderApp('/saved')

  const section = await screen.findByRole('region', { name: 'Saved' })
  expect(section.querySelector('a[href="/sync"]')).toBeNull()
})

test('an empty Saved list with a search filter offers Clear filters', async () => {
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )
  renderApp('/saved?q=zzz')

  expect(await screen.findByText(/no offers match these filters/i)).toBeInTheDocument()
  expect(screen.getAllByRole('button', { name: 'Clear filters' }).length).toBeGreaterThan(1)
  expect(screen.queryByText('No saved offers yet.')).not.toBeInTheDocument()
})

test('another Saved filter is sent with the fixed values', async () => {
  const requests = captureSaved()
  renderApp('/saved?q=python')

  await screen.findByRole('heading', { name: 'Saved' })
  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('q')).toBe('python')
  })
  expect(requests.at(-1)?.searchParams.get('status')).toBe('saved,applied')
  expect(requests.at(-1)?.searchParams.get('include_inactive')).toBe('true')
})
