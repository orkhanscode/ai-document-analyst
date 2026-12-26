import { DefaultChatTransport } from 'ai'
import { api } from '@/lib/api'
import { env } from '@/lib/env'
import { supabase } from '@/lib/supabase'
import type { AnalystMessage, ChatGateway, SourceContext, Thread } from '@/lib/chat-types'

export const chatGateway: ChatGateway = {
  demo: false,
  listThreads: () => api.get<Thread[]>('/chat/threads'),
  createThread: () => api.post<Thread>('/chat/threads', {}),
  deleteThread: (id) => api.delete<void>(`/chat/threads/${id}`),
  loadMessages: (id, signal) => api.get<AnalystMessage[]>(`/chat/threads/${id}/messages?limit=500`, signal),
  context: (id, signal) => api.get<SourceContext>(`/chat/citations/${id}/context`, signal),
  transport: (id) => new DefaultChatTransport<AnalystMessage>({
    api: `${env.apiBaseUrl}/chat/stream`,
    headers: async () => {
      const { data, error } = await supabase.auth.getSession()
      if (error || !data.session) throw new Error('Please sign in again.')
      return { Authorization: `Bearer ${data.session.access_token}` }
    },
    prepareSendMessagesRequest: ({ messages }) => {
      const latest = messages.filter((message) => message.role === 'user').at(-1)
      if (!latest) throw new Error('A question is required.')
      return { body: { threadId: id, messages: [{ id: latest.id, role: 'user', parts: latest.parts.filter((part) => part.type === 'text') }] } }
    },
    fetch: (input, init) => fetch(input, { ...init, signal: init?.signal ? AbortSignal.any([init.signal, AbortSignal.timeout(150_000)]) : AbortSignal.timeout(150_000) }),
  }),
}
