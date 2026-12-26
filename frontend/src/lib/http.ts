import { env } from '@/lib/env'

export class ApiError extends Error {
  status: number
  isNetworkError: boolean

  constructor(message: string, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.isNetworkError = status === 0
  }
}

export async function request<T>(path: string, accessToken: string | null, signal?: AbortSignal, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`)
  if (init.body) headers.set("Content-Type", "application/json")
  let response: Response
  try {
    response = await fetch(`${env.apiBaseUrl}${path}`, {
      ...init,
      headers,
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(30_000)]) : AbortSignal.timeout(30_000),
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError('Could not reach the backend. Check that it is running and try again.')
  }
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = typeof body === 'object' && body !== null && 'detail' in body && typeof body.detail === 'string'
      ? body.detail : `Request failed (${response.status}).`
    throw new ApiError(detail, response.status)
  }
  return body as T
}
