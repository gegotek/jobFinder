import { expect, test } from 'vitest'

import { createQueryClient } from './queryClient.ts'

test('the query client does not retry and always uses the network', () => {
  const client = createQueryClient()

  expect(client.getDefaultOptions().queries).toMatchObject({
    retry: false,
    networkMode: 'always',
  })
  expect(client.getDefaultOptions().mutations).toMatchObject({
    retry: false,
    networkMode: 'always',
  })
})
