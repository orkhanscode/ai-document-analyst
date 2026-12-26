import { request } from '@/lib/http'
import { supabase } from '@/lib/supabase'

async function token() {
  const { data, error } = await supabase.auth.getSession()
  if (error) throw error
  return data.session?.access_token ?? null
}
export const api = {
  async get<T>(path: string, signal?: AbortSignal): Promise<T> { return request<T>(path, await token(), signal) },
  async post<T>(path: string, body: unknown): Promise<T> { return request<T>(path, await token(), undefined, { method: 'POST', body: JSON.stringify(body) }) },
  async delete<T>(path: string): Promise<T> { return request<T>(path, await token(), undefined, { method: 'DELETE' }) },
}
