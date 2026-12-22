import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { offerDetail, offerItem, offerList } from '../test/fixtures.ts'
import { renderApp } from '../test/render.tsx'
import { server } from '../test/server.ts'

function stubState(options?: {
  status?: 'saved' | 'applied' | 'rejected' | 'hidden' | null
  note?: string | null
  listStatus?: 'saved' | 'applied' | 'rejected' | 'hidden' | null
}) {
  const puts: unknown[] = []
  const deletes: string[] = []
  let listCalls = 0
  let currentStatus = options?.status === undefined ? 'saved' : options.status
  let currentNote = options?.note === undefined ? 'Sent CV' : options.note
  let items = [
    offerItem({
      status: options?.listStatus ?? currentStatus,
    }),
  ]

  server.use(
    http.get('/api/v1/offers', () => {
      listCalls += 1
      return HttpResponse.json(offerList({ items, total: items.length }))
    }),
    http.get('/api/v1/offers/:id', ({ params }) => {
      const id = Number(params.id)
      if (id === 31) {
        return HttpResponse.json(
          offerDetail({
            id: 31,
            title: 'Technical Lead C++ (m/f)',
            status: 'applied',
            note: 'B',
            duplicates: [],
          }),
        )
      }
      return HttpResponse.json(
        offerDetail({
          status: currentStatus,
          note: currentNote,
        }),
      )
    }),
    http.put('/api/v1/offers/:id/state', async ({ request }) => {
      const body = await request.json()
      puts.push(body)
      currentStatus = (body as { status: typeof currentStatus }).status
      currentNote = (body as { note: string | null }).note
      if (currentStatus === 'hidden') {
        items = []
      }
      return HttpResponse.json({ status: currentStatus, note: currentNote })
    }),
    http.delete('/api/v1/offers/:id/state', ({ params }) => {
      deletes.push(String(params.id))
      currentStatus = null
      currentNote = null
      items = [offerItem({ status: null })]
      return new HttpResponse(null, { status: 204 })
    }),
  )

  return {
    puts,
    deletes,
    listCalls: () => listCalls,
  }
}

test('changing only the status still sends the existing note', async () => {
  const user = userEvent.setup()
  const state = stubState({ status: 'saved', note: 'Sent CV' })
  renderApp('/?offer=12')

  await user.selectOptions(await screen.findByLabelText('Status'), 'applied')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  await waitFor(() => {
    expect(state.puts).toEqual([{ status: 'applied', note: 'Sent CV' }])
  })
})

test('an empty or blank note is sent as null', async () => {
  const user = userEvent.setup()
  const state = stubState({ status: 'saved', note: 'Sent CV' })
  renderApp('/?offer=12')
  const note = await screen.findByLabelText('Note')

  await user.clear(note)
  await user.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => {
    expect(state.puts.at(-1)).toEqual({ status: 'saved', note: null })
  })

  await user.type(note, '   ')
  await user.click(screen.getByRole('button', { name: 'Save' }))
  await waitFor(() => {
    expect(state.puts.at(-1)).toEqual({ status: 'saved', note: null })
  })
})

test('Save stays disabled without a status and a double click sends one PUT', async () => {
  const user = userEvent.setup()
  const state = stubState({ status: null, note: null })
  renderApp('/?offer=12')

  const save = await screen.findByRole('button', { name: 'Save' })
  expect(save).toBeDisabled()

  await user.selectOptions(screen.getByLabelText('Status'), 'saved')
  expect(save).toBeEnabled()
  await user.dblClick(save)

  await waitFor(() => {
    expect(state.puts).toHaveLength(1)
  })
})

test('saving refreshes the list and hiding keeps the drawer open', async () => {
  const user = userEvent.setup()
  const state = stubState({ status: 'saved', note: 'Sent CV' })
  renderApp('/?offer=12')
  const before = state.listCalls()

  await user.selectOptions(await screen.findByLabelText('Status'), 'hidden')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  await waitFor(() => {
    expect(state.listCalls()).toBeGreaterThan(before)
  })
  await waitFor(() => {
    expect(screen.queryByRole('button', { name: 'C++ Technical Lead' })).not.toBeInTheDocument()
  })
  expect(screen.getByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
})

test('Clear status sends DELETE, empties the form and hides Clear', async () => {
  const user = userEvent.setup()
  const state = stubState({ status: 'saved', note: 'Sent CV' })
  renderApp('/?offer=12')

  await user.click(await screen.findByRole('button', { name: 'Clear status' }))

  await waitFor(() => {
    expect(state.deletes).toEqual(['12'])
  })
  expect(screen.getByLabelText('Status')).toHaveValue('')
  expect(screen.getByLabelText('Note')).toHaveValue('')
  expect(screen.queryByRole('button', { name: 'Clear status' })).not.toBeInTheDocument()
})

test('a refetch while typing keeps the draft note', async () => {
  const user = userEvent.setup()
  stubState({ status: 'saved', note: 'Sent CV' })
  const { queryClient } = renderApp('/?offer=12')
  const note = await screen.findByLabelText('Note')

  await user.clear(note)
  await user.type(note, 'Draft note')
  await queryClient.invalidateQueries()

  expect(screen.getByLabelText('Note')).toHaveValue('Draft note')
})

test('a failed save shows the detail and keeps the draft', async () => {
  const user = userEvent.setup()
  stubState({ status: 'saved', note: 'Sent CV' })
  server.use(
    http.put('/api/v1/offers/:id/state', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Unprocessable Entity',
          status: 422,
          detail: 'status: invalid',
        },
        { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )
  renderApp('/?offer=12')
  const note = await screen.findByLabelText('Note')
  await user.clear(note)
  await user.type(note, 'Keep me')
  await user.click(screen.getByRole('button', { name: 'Save' }))

  expect(await screen.findByText('status: invalid')).toBeInTheDocument()
  expect(screen.getByLabelText('Note')).toHaveValue('Keep me')
})

test('switching offers shows the other offer note', async () => {
  const user = userEvent.setup()
  stubState({ status: 'saved', note: 'A' })
  server.use(
    http.get('/api/v1/offers/:id', ({ params }) => {
      if (String(params.id) === '31') {
        return HttpResponse.json(
          offerDetail({
            id: 31,
            title: 'Technical Lead C++ (m/f)',
            status: 'applied',
            note: 'B',
            duplicates: [],
          }),
        )
      }
      return HttpResponse.json(offerDetail({ status: 'saved', note: 'A' }))
    }),
  )
  renderApp('/?offer=12')
  expect(await screen.findByLabelText('Note')).toHaveValue('A')

  await user.click(screen.getByRole('button', { name: 'Open duplicate from sample_other' }))
  expect(await screen.findByLabelText('Note')).toHaveValue('B')
})

test('reopening an offer after close shows the latest server note', async () => {
  const user = userEvent.setup()
  let note = 'old'
  server.use(
    http.get('/api/v1/offers', () => HttpResponse.json(offerList())),
    http.get('/api/v1/offers/:id', () => HttpResponse.json(offerDetail({ note }))),
  )
  renderApp('/')

  await user.click(await screen.findByRole('button', { name: 'C++ Technical Lead' }))
  expect(await screen.findByLabelText('Note')).toHaveValue('old')
  await user.click(screen.getByRole('button', { name: 'Close' }))
  await waitFor(() => {
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  note = 'new'
  await user.click(screen.getByRole('button', { name: 'C++ Technical Lead' }))
  expect(await screen.findByLabelText('Note')).toHaveValue('new')
})

test('Escape in the note textarea keeps the drawer open', async () => {
  const user = userEvent.setup()
  stubState()
  renderApp('/?offer=12')
  const note = await screen.findByLabelText('Note')

  await user.click(note)
  await user.keyboard('{Escape}')

  expect(screen.getByRole('dialog', { name: 'C++ Technical Lead' })).toBeInTheDocument()
  expect(window.location.search).toContain('offer=12')
})
