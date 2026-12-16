import type { components } from './schema.ts'

export type HealthResponse = components['schemas']['HealthResponse']

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/v1/health')
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`)
  }
  return response.json() as Promise<HealthResponse>
}
