import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { offerKeys, profileKeys } from '../api/queries.ts'
import { offerList, profileBody, providers, syncRun } from '../test/fixtures.ts'
import { renderApp } from '../test/render.tsx'
import { server } from '../test/server.ts'

function stubSync(options?: {
  run?: ReturnType<typeof syncRun>
  history?: ReturnType<typeof syncRun>[]
}) {
  const posts: unknown[] = []
  let historyCalls = 0
  const history = options?.history ?? [syncRun()]
  server.use(
    http.get('/api/v1/providers', () => HttpResponse.json(providers())),
    http.post('/api/v1/sync', async ({ request }) => {
      posts.push(await request.json())
      return HttpResponse.json(options?.run ?? syncRun({ provider: 'mock', sources: ['sample'] }))
    }),
    http.get('/api/v1/sync-runs', ({ request }) => {
      historyCalls += 1
      const page = Number(new URL(request.url).searchParams.get('page') ?? '1')
      return HttpResponse.json({
        items: history,
        total: history.length,
        page,
        page_size: 25,
      })
    }),
  )
  return { posts, historyCalls: () => historyCalls }
}

test('mock is selected by default and sends empty options', async () => {
  const user = userEvent.setup()
  const sync = stubSync()
  renderApp('/sync')

  expect(await screen.findByLabelText('Provider')).toHaveValue('mock')
  await user.click(screen.getByRole('button', { name: 'Run' }))

  await waitFor(() => {
    expect(sync.posts).toEqual([{ provider: 'mock', options: {} }])
  })
})

test('json shows the file input and sends the trimmed file name', async () => {
  const user = userEvent.setup()
  const sync = stubSync({ run: syncRun() })
  renderApp('/sync')

  await user.selectOptions(await screen.findByLabelText('Provider'), 'json')
  expect(screen.getByLabelText('file')).toBeInTheDocument()
  expect(screen.getByText('File name inside the import directory')).toBeInTheDocument()

  await user.type(screen.getByLabelText('file'), ' jjit.json ')
  await user.click(screen.getByRole('button', { name: 'Run' }))

  await waitFor(() => {
    expect(sync.posts).toEqual([{ provider: 'json', options: { file: 'jjit.json' } }])
  })
})

test('a blank file shows Required and switching provider clears the file name', async () => {
  const user = userEvent.setup()
  const sync = stubSync()
  renderApp('/sync')

  await user.selectOptions(await screen.findByLabelText('Provider'), 'json')
  await user.click(screen.getByRole('button', { name: 'Run' }))
  expect(await screen.findByText('Required')).toBeInTheDocument()
  expect(sync.posts).toEqual([])

  await user.type(screen.getByLabelText('file'), 'jobs.json')
  await user.selectOptions(screen.getByLabelText('Provider'), 'mock')
  await user.selectOptions(screen.getByLabelText('Provider'), 'json')
  expect(screen.getByLabelText('file')).toHaveValue('')
})

test('a succeeded run shows the five counts and the sources', async () => {
  const user = userEvent.setup()
  stubSync({
    history: [],
    run: syncRun({
      status: 'succeeded',
      fetched: 10,
      created: 8,
      updated: 2,
      unchanged: 0,
      deactivated: 1,
      sources: ['jjit_mcp'],
    }),
  })
  renderApp('/sync')
  await user.click(await screen.findByRole('button', { name: 'Run' }))

  expect(await screen.findByText('Sync succeeded')).toBeInTheDocument()
  expect(screen.getByText(/fetched 10/i)).toBeInTheDocument()
  expect(screen.getByText(/created 8/i)).toBeInTheDocument()
  expect(screen.getByText(/updated 2/i)).toBeInTheDocument()
  expect(screen.getByText(/unchanged 0/i)).toBeInTheDocument()
  expect(screen.getByText(/deactivated 1/i)).toBeInTheDocument()
  expect(screen.getByText(/jjit_mcp/)).toBeInTheDocument()
})

test('a failed 200 run shows errors and no success text', async () => {
  const user = userEvent.setup()
  stubSync({
    run: syncRun({
      status: 'failed',
      errors: [
        { source: null, external_id: null, error: 'import file not found: missing.json' },
        { source: 'sample', external_id: 'sample-001', error: 'bad salary' },
      ],
    }),
  })
  renderApp('/sync')
  await user.click(await screen.findByRole('button', { name: 'Run' }))

  expect(await screen.findByText('Sync failed. Stored offers did not change.')).toBeInTheDocument()
  expect(screen.getByText('— / —: import file not found: missing.json')).toBeInTheDocument()
  expect(screen.getByText('sample / sample-001: bad salary')).toBeInTheDocument()
  expect(screen.queryByText('Sync succeeded')).not.toBeInTheDocument()
})

test('a 400 shows the problem detail', async () => {
  const user = userEvent.setup()
  stubSync()
  server.use(
    http.post('/api/v1/sync', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Bad Request',
          status: 400,
          detail: '../x.json',
        },
        { status: 400, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )
  renderApp('/sync')
  await user.selectOptions(await screen.findByLabelText('Provider'), 'json')
  await user.type(screen.getByLabelText('file'), '../x.json')
  await user.click(screen.getByRole('button', { name: 'Run' }))

  expect(await screen.findByText('../x.json')).toBeInTheDocument()
})

test('Run is disabled in flight and a double click sends one POST', async () => {
  const user = userEvent.setup()
  let posts = 0
  let release: (() => void) | undefined
  const pending = new Promise<void>((resolve) => {
    release = resolve
  })
  server.use(
    http.get('/api/v1/providers', () => HttpResponse.json(providers())),
    http.get('/api/v1/sync-runs', () =>
      HttpResponse.json({ items: [], total: 0, page: 1, page_size: 25 }),
    ),
    http.post('/api/v1/sync', async () => {
      posts += 1
      await pending
      return HttpResponse.json(syncRun({ provider: 'mock' }))
    }),
  )
  renderApp('/sync')
  const run = await screen.findByRole('button', { name: 'Run' })

  await user.dblClick(run)
  expect(run).toBeDisabled()
  expect(posts).toBe(1)

  release?.()
  expect(await screen.findByText('Sync succeeded')).toBeInTheDocument()
})

test('a finished run refreshes history and invalidates offers and profile', async () => {
  const user = userEvent.setup()
  const sync = stubSync()
  const { queryClient } = renderApp('/sync')
  queryClient.setQueryData(offerKeys.list(''), offerList())
  queryClient.setQueryData(profileKeys.all, profileBody())
  const before = sync.historyCalls()

  await user.click(await screen.findByRole('button', { name: 'Run' }))
  expect(await screen.findByText('Sync succeeded')).toBeInTheDocument()

  await waitFor(() => {
    expect(sync.historyCalls()).toBeGreaterThan(before)
  })
  expect(queryClient.getQueryState(offerKeys.list(''))?.isInvalidated).toBe(true)
  expect(queryClient.getQueryState(profileKeys.all)?.isInvalidated).toBe(true)
})

test('history shows newest runs, unfinished times, error disclosures and paging', async () => {
  const user = userEvent.setup()
  const requests: URL[] = []
  server.use(
    http.get('/api/v1/providers', () => HttpResponse.json(providers())),
    http.get('/api/v1/sync-runs', ({ request }) => {
      const url = new URL(request.url)
      requests.push(url)
      const page = Number(url.searchParams.get('page') ?? '1')
      return HttpResponse.json({
        items:
          page === 1
            ? [
                syncRun({
                  id: 8,
                  status: 'failed',
                  finished_at: null,
                  errors: [
                    { source: 'sample', external_id: 'a', error: 'one' },
                    { source: 'sample', external_id: 'b', error: 'two' },
                  ],
                }),
                syncRun({ id: 7 }),
              ]
            : [syncRun({ id: 6 })],
        total: 26,
        page,
        page_size: 25,
      })
    }),
  )
  renderApp('/sync')

  expect(await screen.findByText(/not finished/)).toBeInTheDocument()
  expect(screen.getByText('2 errors')).toBeInTheDocument()
  await user.click(screen.getByText('2 errors'))
  expect(screen.getByText('sample / a: one')).toBeInTheDocument()
  expect(screen.getByText('sample / b: two')).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Next' }))
  await waitFor(() => {
    expect(requests.at(-1)?.searchParams.get('page')).toBe('2')
  })
})

test('a 200 run returns history to page 1 so the new run is visible', async () => {
  const user = userEvent.setup()
  const requests: URL[] = []
  server.use(
    http.get('/api/v1/providers', () => HttpResponse.json(providers())),
    http.post('/api/v1/sync', () => HttpResponse.json(syncRun({ id: 9, provider: 'mock' }))),
    http.get('/api/v1/sync-runs', ({ request }) => {
      const url = new URL(request.url)
      requests.push(url)
      const page = Number(url.searchParams.get('page') ?? '1')
      return HttpResponse.json({
        items: page === 1 ? [syncRun({ id: 9, provider: 'mock' })] : [syncRun({ id: 6 })],
        total: 26,
        page,
        page_size: 25,
      })
    }),
  )
  renderApp('/sync')

  await user.click(await screen.findByRole('button', { name: 'Next' }))
  expect(await screen.findByText('#6 succeeded · json')).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: 'Run' }))
  expect(await screen.findByText('Sync succeeded')).toBeInTheDocument()
  expect(await screen.findByText('#9 succeeded · mock')).toBeInTheDocument()
  expect(requests.at(-1)?.searchParams.get('page')).toBe('1')
})

test('a failed provider list shows its detail and no Run button', async () => {
  server.use(
    http.get('/api/v1/providers', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Internal Server Error',
          status: 500,
          detail: 'Internal server error',
        },
        { status: 500, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
    http.get('/api/v1/sync-runs', () =>
      HttpResponse.json({ items: [], total: 0, page: 1, page_size: 25 }),
    ),
  )
  renderApp('/sync')

  expect(await screen.findByText('Internal server error')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Run' })).not.toBeInTheDocument()
})
