import { render, screen } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { setupServer } from 'msw/node'
import { afterAll, afterEach, beforeAll, expect, test } from 'vitest'

import App from './App.tsx'

const server = setupServer(
  http.get('/api/v1/health', () => HttpResponse.json({ status: 'ok' })),
)

beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

test('shows the API health status', async () => {
  render(<App />)

  expect(await screen.findByText('API status: ok')).toBeInTheDocument()
})

test('says the API is unavailable when the health check fails', async () => {
  server.use(http.get('/api/v1/health', () => new HttpResponse(null, { status: 503 })))

  render(<App />)

  expect(await screen.findByText('API unavailable')).toBeInTheDocument()
})
