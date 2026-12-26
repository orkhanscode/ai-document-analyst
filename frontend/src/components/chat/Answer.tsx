import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { AnalystMessage, Citation } from '@/lib/chat-types'

export function Markdown({ text, onCitation }: { text: string; onCitation?: (index: number) => void }) {
  const content = onCitation ? text.replace(/\[(\d+)\]/g, '[$1](#citation-$1)') : text
  return <div className="space-y-3 text-sm leading-7 [&_h1]:text-xl [&_h2]:text-lg [&_h3]:font-semibold [&_p]:my-3 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_table]:my-4 [&_table]:w-full [&_table]:border-collapse [&_th]:border [&_th]:bg-muted [&_th]:px-3 [&_th]:py-2 [&_td]:border [&_td]:px-3 [&_td]:py-2 [&_pre]:overflow-x-auto [&_pre]:rounded-lg [&_pre]:bg-muted [&_pre]:p-4">
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={{ a: ({ href, children }) => href?.startsWith('#citation-') && onCitation ? <button className="mx-0.5 inline-flex size-5 items-center justify-center rounded-full bg-foreground text-[10px] text-background" onClick={() => onCitation(Number(href.split('-').at(-1)))} aria-label={`Open source ${children}`}>{children}</button> : <a href={href} target="_blank" rel="noopener noreferrer" className="underline">{children}</a> }}>{content}</ReactMarkdown>
  </div>
}

export function Answer({ message, onSource }: { message: AnalystMessage; onSource: (citation: Citation) => void }) {
  const text = message.parts.filter((part) => part.type === 'text').map((part) => part.text).join('')
  const citations = message.parts.filter((part) => part.type === 'data-citation').map((part) => part.data)
  return <article className={`max-w-full ${message.role === 'user' ? 'ml-auto w-fit rounded-2xl bg-muted px-5 py-3' : 'w-full'}`}>
    {message.role === 'assistant' && <p className="mb-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">AI Document Analyst</p>}
    {message.role === 'user' ? <p className="whitespace-pre-wrap text-sm leading-7">{text}</p> : <Markdown text={text} onCitation={(index) => { const citation = citations.find((item) => item.citationIndex === index); if (citation) onSource(citation) }} />}
    {!!citations.length && <div className="mt-5 flex flex-wrap gap-2">{citations.map((citation) => <button key={citation.citationIndex} onClick={() => onSource(citation)} className="max-w-full rounded-lg border px-3 py-2 text-left text-xs hover:bg-muted"><span className="mr-2 font-semibold">[{citation.citationIndex}]</span>{citation.ticker} · {citation.form} · {citation.fiscalYear ?? citation.filingDate}{citation.page ? ` · p.${citation.page}` : ''}</button>)}</div>}
  </article>
}
