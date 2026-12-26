import { request } from '@/lib/http'
import { supabase } from '@/lib/supabase'

export const api = {
  async get<T>(path: string, signal?: AbortSignal): Promise<T> {
    const { data, error } = await supabase.auth.getSession()
    if (error) throw error
    return request<T>(path, data.session?.access_token ?? null, signal)
  },
}
