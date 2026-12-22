import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { offerDetail, offerItem, offerList } from '../test/fixtures.ts'
import { renderApp } from '../test/render.tsx'
import { server } from '../test/server.ts'

function stubOffers(detail = offerDetail()) {
  const detailRequests: string[] = []
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList())),
    http.get('/api/v1/offers/:id', ({ params }) => {
      detailRequests.push(String(params.id))
      return HttpResponse.json(detail)
    }),
  )
  return detailRequests
}

test('clicking a row title opens the drawer for that offer', async () => {
  const user = userEvent.setup()
  const detailRequests = stubOffers()
  renderApp('/')

  await user.click(await screen.findByRole('button', { name: 'C++ Technical Lead' }))

  await waitFor(() => {
    expect(window.location.search).toContain('offer=12')
  })
  expect(detailRequests).toContain('12')
  const dialog = await screen.findByRole('dialog', { name: 'C++ Technical Lead' })
  expect(dialog).toHaveFocus()
  expect(dialog).toHaveClass(
    'fixed',
    'inset-y-0',
    'right-0',
    'w-full',
    'max-w-xl',
    'overflow-y-auto',
    'bg-white',
    'shadow-xl',
  )
  expect(screen.getByRole('button', { name: 'C++ Technical Lead' })).toBeInTheDocument()
})

test('opening /?offer=12&q=c%2B%2B shows the drawer and the filtered list', async () => {
  const listRequests: URL[] = []
  server.use(
    http.get('/api/v1/offers', ({ request }) => {
      listRequests.push(new URL(request.url))
      return HttpResponse.json(offerList())
    }),
    http.get('/api/v1/offers/:id', () => HttpResponse.json(offerDetail())),
  )

  renderApp('/?offer=12&q=c%2B%2B')

  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(listRequests.at(-1)?.searchParams.get('q')).toBe('c++')
})

test.each(['abc', '0', '-3'])('offer=%s requests no detail and shows no drawer', async (value) => {
  const detailRequests = stubOffers()
  renderApp(`/?offer=${value}`)

  expect(await screen.findByRole('button', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(detailRequests).toEqual([])
})

test('the breakdown shows labelled criteria, points and the reason', async () => {
  stubOffers()
  renderApp('/?offer=12')

  expect(await screen.findByText('Technology')).toBeInTheDocument()
  expect(screen.getByText('29.75 / 35')).toBeInTheDocument()
  expect(
    screen.getByText("required skills known 3/4 (missing rust); profile core skills 2/2"),
  ).toBeInTheDocument()
})

test('an excluded offer shows Excluded and the reason without points', async () => {
  stubOffers(
    offerDetail({
      score: {
        total: 0,
        version: '1',
        breakdown: [
          { criterion: 'exclusion', points: 0, max: 0, reason: 'excluded: embedded automotive' },
        ],
      },
    }),
  )
  renderApp('/?offer=12')

  expect(await screen.findByText('Excluded')).toBeInTheDocument()
  expect(screen.getByText('excluded: embedded automotive')).toBeInTheDocument()
  expect(screen.queryByText('0.00 / 0')).not.toBeInTheDocument()
})

test('opening a duplicate requests that offer and Back returns to the first', async () => {
  const user = userEvent.setup()
  const detailRequests: string[] = []
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList())),
    http.get('/api/v1/offers/:id', ({ params }) => {
      const id = String(params.id)
      detailRequests.push(id)
      if (id === '31') {
        return HttpResponse.json(
          offerDetail({
            id: 31,
            title: 'Technical Lead C++ (m/f)',
            source: 'sample_other',
            duplicates: [{ id: 12, source: 'jjit_mcp', url: 'https://justjoin.it/job-offer/cpp' }],
          }),
        )
      }
      return HttpResponse.json(offerDetail())
    }),
  )
  renderApp('/?offer=12')

  await user.click(await screen.findByRole('button', { name: 'Open duplicate from sample_other' }))

  await waitFor(() => {
    expect(window.location.search).toContain('offer=31')
  })
  expect(detailRequests).toContain('31')
  expect(await screen.findByRole('dialog', { name: 'Technical Lead C++ (m/f)' })).toBeInTheDocument()

  window.history.back()
  await waitFor(() => {
    expect(window.location.search).toContain('offer=12')
  })
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
})

test('changing a filter or the page keeps the drawer open', async () => {
  const user = userEvent.setup()
  stubOffers()
  renderApp('/?offer=12&page=2')
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()

  await user.click(screen.getByLabelText('Remote'))
  await waitFor(() => {
    expect(window.location.search).toContain('work_mode=remote')
  })
  expect(window.location.search).toContain('offer=12')
  expect(screen.getByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
})

test('Escape and Close remove offer and return focus to the row', async () => {
  const user = userEvent.setup()
  stubOffers()
  renderApp('/')
  await user.click(await screen.findByRole('button', { name: 'C++ Technical Lead' }))
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()

  await user.keyboard('{Escape}')
  await waitFor(() => {
    expect(window.location.search).not.toContain('offer=')
  })
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  expect(document.getElementById('offer-row-12')).toHaveFocus()

  await user.click(screen.getByRole('button', { name: 'C++ Technical Lead' }))
  await user.click(await screen.findByRole('button', { name: 'Close' }))
  await waitFor(() => {
    expect(window.location.search).not.toContain('offer=')
  })
  expect(document.getElementById('offer-row-12')).toHaveFocus()
})

test('closing the drawer focuses the heading when the row is gone', async () => {
  const user = userEvent.setup()
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
    http.get('/api/v1/offers/:id', () => HttpResponse.json(offerDetail())),
  )
  renderApp('/?offer=12')
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Close' }))
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
  expect(document.getElementById('offers-heading')).toHaveFocus()
})

test('a missing offer shows the problem detail and can be closed', async () => {
  const user = userEvent.setup()
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList())),
    http.get('/api/v1/offers/:id', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Not Found',
          status: 404,
          detail: 'No offer with id 42',
        },
        { status: 404, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )
  renderApp('/?offer=42')

  expect(await screen.findByText('No offer with id 42')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Close' }))
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

test('only http and https URLs become links in the drawer', async () => {
  const user = userEvent.setup()
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(
        offerList({
          items: [offerItem({ id: 12, title: 'Safe offer', url: 'https://example.com/job' })],
        }),
      ),
    ),
    http.get('/api/v1/offers/:id', () =>
      HttpResponse.json(
        offerDetail({
          title: 'Safe offer',
          url: 'https://example.com/job',
          duplicates: [
            { id: 31, source: 'sample_other', url: '' },
            { id: 32, source: 'script_source', url: 'javascript:alert(1)' },
          ],
        }),
      ),
    ),
  )
  renderApp('/')
  await user.click(await screen.findByRole('button', { name: 'Safe offer' }))

  expect(await screen.findByRole('link', { name: 'Open on jjit_mcp' })).toHaveAttribute(
    'href',
    'https://example.com/job',
  )
  expect(screen.queryByRole('link', { name: /sample_other/ })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /script_source/ })).not.toBeInTheDocument()
})

test('empty and script offer URLs render no source link', async () => {
  stubOffers(offerDetail({ url: '', duplicates: [] }))
  renderApp('/?offer=12')
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Open on jjit_mcp' })).not.toBeInTheDocument()
})

test('a javascript offer URL renders no source link', async () => {
  stubOffers(offerDetail({ url: 'javascript:alert(1)', duplicates: [] }))
  renderApp('/?offer=12')
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Open on jjit_mcp' })).not.toBeInTheDocument()
})

test('Escape in the Search filter keeps the drawer open', async () => {
  const user = userEvent.setup()
  stubOffers()
  renderApp('/?offer=12')
  expect(await screen.findByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()

  await user.click(screen.getByLabelText('Search'))
  await user.keyboard('{Escape}')

  expect(screen.getByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(window.location.search).toContain('offer=12')
})

test('a description with HTML is shown as literal text', async () => {
  stubOffers(offerDetail({ description: '<b>bold</b>' }))
  renderApp('/?offer=12')

  expect(await screen.findByText('<b>bold</b>')).toBeInTheDocument()
})
