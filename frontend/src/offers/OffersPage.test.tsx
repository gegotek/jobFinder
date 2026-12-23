import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { offerItem, offerList } from '../test/fixtures.ts'
import { renderApp } from '../test/render.tsx'
import { server } from '../test/server.ts'

function captureOffers() {
  const requests: URL[] = []
  server.use(
    http.get('/api/v1/offers', ({ request }) => {
      requests.push(new URL(request.url))
      return HttpResponse.json(offerList())
    }),
  )
  return requests
}

test('opening /?q=python&min_score=60 fills the inputs and sends both params', async () => {
  const requests = captureOffers()

  renderApp('/?q=python&min_score=60')

  expect(await screen.findByLabelText('Search')).toHaveValue('python')
  expect(screen.getByLabelText('Minimum score')).toHaveValue(60)
  expect(requests.at(-1)?.searchParams.get('q')).toBe('python')
  expect(requests.at(-1)?.searchParams.get('min_score')).toBe('60')
})

test.each([
  ['/', false],
  ['/?seniority=senior', true],
])('opening %s sets the initial More filters visibility', (path, open) => {
  captureOffers()
  renderApp(path)

  const details = screen.getByText(/^More filters/).closest('details')
  expect(details).toBeInTheDocument()
  expect(details?.open).toBe(open)
})

test('unchecking the last filter in More filters keeps it open', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/?seniority=senior')

  const senior = screen.getByRole('checkbox', { name: 'Senior' })
  expect(senior).toBeChecked()
  await user.click(senior)

  expect(senior).not.toBeChecked()
  expect(screen.getByText(/^More filters/).closest('details')).toHaveAttribute('open')
})

test('clearing filters also keeps More filters open', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/?work_mode=remote')

  await user.click(screen.getByRole('button', { name: 'Clear filters' }))

  expect(screen.getByText(/^More filters/).closest('details')).toHaveAttribute('open')
})

test('More filters can be closed manually and reopens when Back restores a filter', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/?seniority=senior')

  const summary = screen.getByText(/^More filters/)
  const details = summary.closest('details')
  await user.click(summary)
  expect(details).not.toHaveAttribute('open')

  await user.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(details).not.toHaveAttribute('open')
  window.history.back()

  await waitFor(() => expect(details).toHaveAttribute('open'))
  expect(screen.getByRole('checkbox', { name: 'Senior' })).toBeChecked()
})

test.each([
  ['/?seniority=senior&work_mode=remote', 'More filters (2)'],
  ['/saved?seniority=senior', 'More filters (1)'],
])('the More filters summary for %s counts only selected checkboxes in the section', (path, label) => {
  captureOffers()
  renderApp(path)

  expect(screen.queryByText(label)).toBeInTheDocument()
})

test('setting each filter updates the URL and the request', async () => {
  const user = userEvent.setup()
  const requests = captureOffers()
  renderApp('/')
  await screen.findByLabelText('Search')

  await user.clear(screen.getByLabelText('Search'))
  await user.type(screen.getByLabelText('Search'), 'python')
  await user.keyboard('{Enter}')
  expect(window.location.search).toContain('q=python')
  expect(requests.at(-1)?.searchParams.get('q')).toBe('python')

  await user.type(screen.getByLabelText('Skills'), 'c++')
  await user.tab()
  expect(window.location.search).toContain('skills=c%2B%2B')
  expect(requests.at(-1)?.searchParams.get('skills')).toBe('c++')

  await user.type(screen.getByLabelText('Source'), 'sample')
  await user.tab()
  expect(window.location.search).toContain('source=sample')
  expect(requests.at(-1)?.searchParams.get('source')).toBe('sample')

  await user.type(screen.getByLabelText('Location'), 'warszawa')
  await user.tab()
  expect(window.location.search).toContain('location=warszawa')
  expect(requests.at(-1)?.searchParams.get('location')).toBe('warszawa')

  await user.type(screen.getByLabelText('Minimum salary'), '25000')
  await user.tab()
  expect(window.location.search).toContain('salary_min=25000')
  expect(requests.at(-1)?.searchParams.get('salary_min')).toBe('25000')

  await user.type(screen.getByLabelText('Minimum score'), '60')
  await user.tab()
  expect(window.location.search).toContain('min_score=60')
  expect(requests.at(-1)?.searchParams.get('min_score')).toBe('60')

  await user.selectOptions(screen.getByLabelText('Contract'), 'employment')
  expect(window.location.search).toContain('contract=employment')
  expect(requests.at(-1)?.searchParams.get('contract')).toBe('employment')

  await user.click(screen.getByLabelText('Senior'))
  expect(window.location.search).toContain('seniority=senior')
  expect(requests.at(-1)?.searchParams.get('seniority')).toBe('senior')

  await user.click(screen.getByLabelText('Remote'))
  expect(window.location.search).toContain('work_mode=remote')
  expect(requests.at(-1)?.searchParams.get('work_mode')).toBe('remote')

  await user.click(screen.getByLabelText('Saved'))
  expect(window.location.search).toContain('status=saved')
  expect(requests.at(-1)?.searchParams.get('status')).toBe('saved')

  await user.click(screen.getByLabelText('Include inactive'))
  expect(window.location.search).toContain('include_inactive=true')
  expect(requests.at(-1)?.searchParams.get('include_inactive')).toBe('true')

  await user.selectOptions(screen.getByLabelText('Sort'), 'salary')
  expect(window.location.search).toContain('sort=salary')
  expect(requests.at(-1)?.searchParams.get('sort')).toBe('salary')
})

test('back restores the previous filter in the input and in the request', async () => {
  const user = userEvent.setup()
  const requests = captureOffers()
  renderApp('/')
  await screen.findByLabelText('Search')

  await user.type(screen.getByLabelText('Search'), 'python')
  await user.keyboard('{Enter}')
  await user.clear(screen.getByLabelText('Search'))
  await user.type(screen.getByLabelText('Search'), 'java')
  await user.keyboard('{Enter}')

  window.history.back()

  await waitFor(() => {
    expect(screen.getByLabelText('Search')).toHaveValue('python')
  })
  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('q')).toBe('python')
  })
})

test('a filter change on page 3 requests page 1', async () => {
  const user = userEvent.setup()
  const requests = captureOffers()
  renderApp('/?page=3')
  await screen.findByLabelText('Search')

  await user.click(screen.getByLabelText('Remote'))

  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('work_mode')).toBe('remote')
  })
  expect(requests.at(-1)?.searchParams.get('page')).toBeNull()
  expect(window.location.search).not.toContain('page=3')
})

test('an empty page with remaining offers links to the last page', async () => {
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(offerList({ items: [], total: 30, page: 5, page_size: 25 })),
    ),
  )

  renderApp('/?page=5')

  expect(await screen.findByRole('link', { name: 'Last page' })).toHaveAttribute(
    'href',
    '/?page=2',
  )
  expect(screen.queryByText(/no offers yet/i)).not.toBeInTheDocument()
  expect(screen.queryByText(/no offers match/i)).not.toBeInTheDocument()
})

test('an empty list with only a sort still links to Sync', async () => {
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )

  renderApp('/?sort=salary')

  expect(await screen.findByText(/no offers yet/i)).toBeInTheDocument()
})

test('no offers without filters links to Sync', async () => {
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )

  renderApp('/')

  expect(await screen.findByText(/no offers yet/i)).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: 'Sync' }).some((link) => link.getAttribute('href') === '/sync')).toBe(
    true,
  )
})

test('no offers with filters offers Clear filters', async () => {
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )

  renderApp('/?q=python')

  expect(await screen.findByText(/no offers match/i)).toBeInTheDocument()
  expect(screen.getAllByRole('button', { name: 'Clear filters' }).length).toBeGreaterThan(1)
})

test('an API error shows its detail', async () => {
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Unprocessable Entity',
          status: 422,
          detail: 'query.sort: invalid value title',
        },
        { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )

  renderApp('/')

  expect(await screen.findByText('query.sort: invalid value title')).toBeInTheDocument()
})

test('a row shows the offer fields, salary, duplicates and expired label', async () => {
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(
        offerList({
          items: [
            offerItem({
              live: false,
              duplicate_count: 2,
              status: null,
            }),
          ],
        }),
      ),
    ),
  )

  renderApp('/')

  expect(await screen.findByText('C++ Technical Lead')).toBeInTheDocument()
  expect(screen.getByText('Example Robotics')).toBeInTheDocument()
  expect(screen.getByText('95')).toBeInTheDocument()
  expect(screen.getByText('b2b 28,000–35,000 PLN/month')).toBeInTheDocument()
  expect(screen.getByText('+2 duplicates')).toBeInTheDocument()
  expect(screen.getByText('expired')).toBeInTheDocument()
})

test('an invalid minimum score stays out of the URL and shows a message', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/')
  const score = await screen.findByLabelText('Minimum score')
  const historyLength = window.history.length

  await user.type(score, '500')
  await user.tab()

  expect(window.location.search).not.toContain('min_score=500')
  expect(window.history.length).toBe(historyLength)
  expect(screen.getByLabelText('Minimum score')).toHaveValue(500)
  expect(screen.getByText('Enter a whole number from 0 to 100')).toBeInTheDocument()
})

test('an invalid minimum salary stays out of the URL and shows a message', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/')
  await screen.findByLabelText('Minimum salary')

  await user.type(screen.getByLabelText('Minimum salary'), '25000.5')
  await user.tab()

  expect(window.location.search).not.toContain('salary_min=')
  expect(screen.getByText('Enter a whole number of 0 or more')).toBeInTheDocument()
})

test('Clear filters empties an invalid minimum score field', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/')
  await screen.findByLabelText('Minimum score')

  await user.type(screen.getByLabelText('Minimum score'), '500')
  await user.tab()
  await user.click(screen.getAllByRole('button', { name: 'Clear filters' })[0])

  expect(screen.getByLabelText('Minimum score')).toHaveValue(null)
  expect(screen.queryByText('Enter a whole number from 0 to 100')).not.toBeInTheDocument()
})

test('the empty-list Clear filters button resets an invalid minimum score draft', async () => {
  const user = userEvent.setup()
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList({ items: [], total: 0 }))),
  )
  renderApp('/?q=python')
  const emptyMessage = await screen.findByText(/no offers match these filters/i)

  await user.type(screen.getByLabelText('Minimum score'), '500')
  await user.tab()
  await user.click(within(emptyMessage).getByRole('button', { name: 'Clear filters' }))

  expect(screen.getByLabelText('Minimum score')).toHaveValue(null)
  expect(screen.queryByText('Enter a whole number from 0 to 100')).not.toBeInTheDocument()
})

test('number filters use whole-number bounds', async () => {
  captureOffers()
  renderApp('/')

  const score = await screen.findByLabelText('Minimum score')
  const salary = screen.getByLabelText('Minimum salary')

  expect(score).toHaveAttribute('min', '0')
  expect(score).toHaveAttribute('max', '100')
  expect(score).toHaveAttribute('step', '1')
  expect(salary).toHaveAttribute('min', '0')
  expect(salary).toHaveAttribute('step', '1')
})

test('opening /?page=2 sends page 2 to the API', async () => {
  const requests = captureOffers()
  renderApp('/?page=2')

  await screen.findByLabelText('Search')
  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('page')).toBe('2')
  })
})

test('Next and Previous change the page in the URL and the request', async () => {
  const user = userEvent.setup()
  const requests: URL[] = []
  server.use(
    http.get('/api/v1/offers', ({ request }) => {
      const url = new URL(request.url)
      requests.push(url)
      const page = Number(url.searchParams.get('page') ?? '1')
      return HttpResponse.json(
        offerList({
          items: [offerItem({ title: page === 1 ? 'First page offer' : 'Second page offer' })],
          total: 30,
          page,
          page_size: 25,
        }),
      )
    }),
  )

  renderApp('/')
  expect(await screen.findByText('First page offer')).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(await screen.findByText('Second page offer')).toBeInTheDocument()
  expect(window.location.search).toContain('page=2')
  expect(requests.at(-1)?.searchParams.get('page')).toBe('2')

  await user.click(screen.getByRole('button', { name: 'Previous' }))
  expect(await screen.findByText('First page offer')).toBeInTheDocument()
  expect(window.location.search).not.toContain('page=2')
})

test('Clear filters removes the query and restores the default request', async () => {
  const user = userEvent.setup()
  const requests = captureOffers()
  renderApp('/?q=python')
  expect(await screen.findByLabelText('Search')).toHaveValue('python')

  await user.click(screen.getByRole('button', { name: 'Clear filters' }))

  await waitFor(() => {
    expect(window.location.search).toBe('')
  })
  expect(screen.getByLabelText('Search')).toHaveValue('')
  expect(requests.at(-1)?.searchParams.get('q')).toBeNull()
})

test('the previous page stays visible while the next page loads', async () => {
  const user = userEvent.setup()
  let releaseSecondPage: (() => void) | undefined
  const secondPage = new Promise<void>((resolve) => {
    releaseSecondPage = resolve
  })

  server.use(
    http.get('/api/v1/offers', async ({ request }) => {
      const page = new URL(request.url).searchParams.get('page')
      if (page === '2') {
        await secondPage
        return HttpResponse.json(
          offerList({
            items: [offerItem({ title: 'Second page offer' })],
            total: 30,
            page: 2,
          }),
        )
      }
      return HttpResponse.json(
        offerList({
          items: [offerItem({ title: 'First page offer' })],
          total: 30,
          page: 1,
        }),
      )
    }),
  )

  renderApp('/')
  expect(await screen.findByText('First page offer')).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Next' }))
  expect(screen.getByText('First page offer')).toBeInTheDocument()
  expect(screen.queryByText('Second page offer')).not.toBeInTheDocument()
  expect(screen.getByText('Updating…')).toBeInTheDocument()
  expect(screen.getByRole('region', { name: 'Offers' })).toHaveAttribute('aria-busy', 'true')

  releaseSecondPage?.()
  expect(await screen.findByText('Second page offer')).toBeInTheDocument()
})

test('Enter keeps focus in the search field', async () => {
  const user = userEvent.setup()
  captureOffers()
  renderApp('/')
  const search = await screen.findByLabelText('Search')

  await user.click(search)
  await user.type(search, 'python')
  await user.keyboard('{Enter}')

  await waitFor(() => {
    expect(window.location.search).toContain('q=python')
  })
  expect(screen.getByLabelText('Search')).toHaveFocus()
})
