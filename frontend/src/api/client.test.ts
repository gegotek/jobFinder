import { HttpResponse, http } from 'msw'
import { expect, test } from 'vitest'

import { server } from '../test/server.ts'
import { ApiError, request } from './client.ts'

test('a problem+json 422 becomes an ApiError with its status and detail', async () => {
  server.use(
    http.get('/api/v1/offers', () =>
      HttpResponse.json(
        {
          type: 'about:blank',
          title: 'Unprocessable Entity',
          status: 422,
          detail: 'query.min_score: Input should be less than or equal to 100',
        },
        { status: 422, headers: { 'Content-Type': 'application/problem+json' } },
      ),
    ),
  )

  await expect(request('/offers')).rejects.toEqual(
    expect.objectContaining({
      name: 'ApiError',
      status: 422,
      detail: 'query.min_score: Input should be less than or equal to 100',
    }),
  )
  await expect(request('/offers')).rejects.toBeInstanceOf(ApiError)
})

test('a plain-text 400 becomes an ApiError with a readable detail', async () => {
  server.use(
    http.get('/api/v1/offers', () => new HttpResponse('Invalid host header', { status: 400 })),
  )

  await expect(request('/offers')).rejects.toMatchObject({
    status: 400,
    detail: 'Invalid host header',
  })
})

test('an empty 500 becomes an ApiError with a readable detail', async () => {
  server.use(http.get('/api/v1/offers', () => new HttpResponse(null, { status: 500 })))

  const error = await request('/offers').catch((caught: unknown) => caught)

  expect(error).toBeInstanceOf(ApiError)
  expect(error).toMatchObject({ status: 500 })
  expect((error as ApiError).detail.length).toBeGreaterThan(0)
  expect((error as ApiError).detail).not.toMatch(/JSON|Unexpected/i)
})

test('a network failure becomes status 0 and detail API unavailable', async () => {
  server.use(http.get('/api/v1/offers', () => HttpResponse.error()))

  await expect(request('/offers')).rejects.toMatchObject({
    status: 0,
    detail: 'API unavailable',
  })
})

test('a 204 resolves to undefined', async () => {
  server.use(http.delete('/api/v1/offers/12/state', () => new HttpResponse(null, { status: 204 })))

  await expect(request('/offers/12/state', { method: 'DELETE' })).resolves.toBeUndefined()
})
