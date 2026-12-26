import { useEffect, useRef, useState } from 'react'
import { X, ExternalLink } from 'lucide-react'
import type { ChatGateway, Citation, SourceContext } from '@/lib/chat-types'
import { Markdown } from '@/components/chat/Answer'

export function SourcePanel({ citation, gateway, close }: { citation: Citation; gateway: ChatGateway; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [context, setContext] = useState<SourceContext | null>(null)
  const [unavailable, setUnavailable] = useState(false)
  useEffect(() => {
    dialog.current?.showModal()
    const controller = new AbortController()
    void gateway.context(citation.chunkId, controller.signal).then((value) => { if (!controller.signal.aborted) setContext(value) }).catch(() => { if (!controller.signal.aborted) setUnavailable(true) })
    return () => controller.abort()
  }, [citation.chunkId, gateway])
  return <dialog ref={dialog} onCancel={close} onClose={close} aria-labelledby="source-title" className="fixed inset-y-0 left-auto right-0 m-0 h-svh max-h-svh w-full max-w-xl border-l bg-background p-0 text-foreground shadow-xl backdrop:bg-black/25">
    <header className="sticky top-0 flex items-start justify-between gap-4 border-b bg-background p-6"><div><p className="text-xs uppercase tracking-widest text-muted-foreground">Source [{citation.citationIndex}]</p><h2 id="source-title" className="mt-2 text-lg font-semibold">{citation.ticker} · {citation.form}</h2><p className="mt-1 text-xs text-muted-foreground">Filed {citation.filingDate}{citation.fiscalYear ? ` · Fiscal ${citation.fiscalYear}` : ''}</p></div><button autoFocus onClick={close} aria-label="Close source" className="rounded p-2 hover:bg-muted"><X size={18} /></button></header>
    <div className="space-y-6 p-6"><a href={citation.sourceUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-2 text-sm underline">Open original filing <ExternalLink size={14} /></a>
      <section className="rounded-xl border bg-muted/40 p-4"><h3 className="mb-2 text-xs font-semibold uppercase tracking-wide">Cited excerpt</h3><p className="whitespace-pre-wrap text-sm leading-7">{citation.excerpt}</p></section>
      {unavailable && <p role="status" className="text-xs text-muted-foreground">Full context is unavailable. The saved excerpt is shown above.</p>}
      {!context && !unavailable && <p role="status" className="text-sm text-muted-foreground">Loading source context…</p>}
      {context?.tableMarkdown && <section className="overflow-x-auto"><h3 className="text-sm font-semibold">Financial table</h3><Markdown text={context.tableMarkdown} /></section>}
      {context?.passages.map((passage) => <section key={passage.chunkId} className={`rounded-xl p-4 ${passage.anchor ? 'border bg-muted/40' : 'text-muted-foreground'}`}><p className="mb-3 text-xs font-semibold">{passage.anchor ? 'Cited passage' : 'Surrounding context'}{passage.section ? ` · ${passage.section}` : ''}</p><p className="whitespace-pre-wrap text-sm leading-7">{passage.text}</p></section>)}
    </div>
  </dialog>
}
