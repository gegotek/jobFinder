import { QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { BrowserRouter } from 'react-router'

import App from '../App.tsx'
import { createQueryClient } from '../api/queryClient.ts'

export function renderApp(path = '/') {
  window.history.replaceState(null, '', path)

  return render(
    <QueryClientProvider client={createQueryClient()}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>,
  )
}
