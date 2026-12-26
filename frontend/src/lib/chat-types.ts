import type { ChatTransport, UIMessage } from 'ai'
export type Citation = { citationIndex: number; chunkId: string; excerpt: string; ticker: string; form: string; filingDate: string; fiscalYear?: number | null; sourceUrl: string; section?: string | null; page?: string | null }
export type AnalystMessage = UIMessage<unknown, { citation: Citation; status: { message: string } }>
export type Thread = { id: string; title: string | null; created_at: string; updated_at: string }
export type SourceContext = { chunkId: string; ticker: string; sourceUrl: string; tableMarkdown?: string | null; passages: { chunkId: string; text: string; anchor: boolean; section?: string | null }[] }
export interface ChatGateway {
  demo: boolean
  listThreads(): Promise<Thread[]>
  createThread(): Promise<Thread>
  deleteThread(id: string): Promise<void>
  loadMessages(id: string, signal?: AbortSignal): Promise<AnalystMessage[]>
  context(id: string, signal?: AbortSignal): Promise<SourceContext>
  transport(id: string): ChatTransport<AnalystMessage>
}
