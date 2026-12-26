import { useChat } from '@ai-sdk/react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowUp, Square } from 'lucide-react'
import { Answer } from '@/components/chat/Answer'
import { SourcePanel } from '@/components/chat/SourcePanel'
import type { AnalystMessage, ChatGateway, Citation } from '@/lib/chat-types'

export function Conversation({ id, initial, gateway, saved, draft = '' }: { id: string; initial: AnalystMessage[]; gateway: ChatGateway; saved: () => void; draft?: string }) {
  const [input, setInput] = useState(draft)
  const [pipeline, setPipeline] = useState('')
  const [source, setSource] = useState<Citation | null>(null)
  const end = useRef<HTMLDivElement>(null)
  const transport = useMemo(() => gateway.transport(id), [gateway, id])
  const { messages, sendMessage, regenerate, status, error, stop } = useChat<AnalystMessage>({ id, messages: initial, transport, onData: (part) => { if (part.type === 'data-status') setPipeline(part.data.message) }, onFinish: () => { setPipeline(''); saved() }, onError: () => setPipeline('') })
  const busy = status === 'submitted' || status === 'streaming'
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages.length, status])
  useEffect(() => () => { void stop() }, [stop])
  return <div className="flex min-h-0 flex-1 flex-col">
    <div className="flex-1 overflow-y-auto"><div className="mx-auto w-full max-w-3xl space-y-9 px-5 py-10 sm:px-10">
      {!messages.length && <div className="py-14"><p className="mb-3 text-xs uppercase tracking-widest text-muted-foreground">A clearer view of your filings</p><h1 className="text-3xl font-medium tracking-tight">What would you like to understand?</h1><p className="mt-4 text-sm leading-7 text-muted-foreground">Ask a focused question about the companies and reporting periods in your corpus.</p></div>}
      {messages.map((message) => <Answer key={message.id} message={message} onSource={setSource} />)}
      {busy && <p role="status" className="animate-pulse text-sm text-muted-foreground">{pipeline || 'Preparing your answer…'}</p>}
      {error && <div role="alert" className="rounded-xl border p-4 text-sm"><p className="text-destructive">{error.message}</p><button className="mt-2 underline" onClick={() => { void regenerate() }}>Try again</button></div>}
      <div ref={end} />
    </div></div>
    <div className="mx-auto w-full max-w-3xl px-5 pb-5 sm:px-10"><form className="rounded-2xl border bg-background p-3 shadow-sm" onSubmit={(event) => { event.preventDefault(); if (!input.trim() || busy) return; void sendMessage({ text: input.trim() }); setInput('') }}>
      <label htmlFor="question" className="sr-only">Ask about your filings</label><textarea id="question" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit() } }} placeholder="Ask about a company, filing, or financial topic…" maxLength={20000} rows={2} disabled={busy} className="max-h-48 w-full resize-y bg-transparent p-2 text-sm leading-6 outline-none" />
      <div className="flex items-center justify-between gap-3"><span className="px-2 text-[11px] text-muted-foreground">{gateway.demo ? 'Local demo · sample replies only' : 'Answers are checked against retrieved sources.'}</span>{busy ? <button type="button" onClick={() => { void stop(); setPipeline('') }} aria-label="Stop response" className="flex size-9 items-center justify-center rounded-xl bg-foreground text-background"><Square size={14} /></button> : <button type="submit" disabled={!input.trim()} aria-label="Send question" className="flex size-9 items-center justify-center rounded-xl bg-foreground text-background disabled:opacity-30"><ArrowUp size={18} /></button>}</div>
    </form><p className="mt-3 text-center text-[10px] text-muted-foreground">Verify important figures in the original filing. This is research support, not investment advice.</p></div>
    {source && <SourcePanel key={source.chunkId} citation={source} gateway={gateway} close={() => setSource(null)} />}
  </div>
}
