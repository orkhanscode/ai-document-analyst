import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { FileText, Plus, LogOut, Trash2, PanelLeft, X } from 'lucide-react'
import { Conversation } from '@/components/chat/Conversation'
import type { AnalystMessage, ChatGateway, Thread } from '@/lib/chat-types'

export function ChatWorkspace({ gateway, email, signOut }: { gateway: ChatGateway; email: string; signOut: () => Promise<void> | void }) {
  const { threadId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [threads, setThreads] = useState<Thread[]>([])
  const [loaded, setLoaded] = useState<{ id: string; messages: AnalystMessage[] } | null>(null)
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)
  const [creating, setCreating] = useState(false)
  const refresh = useCallback(() => { void gateway.listThreads().then(setThreads).catch((cause: unknown) => setError(cause instanceof Error ? cause.message : 'Could not load conversations.')) }, [gateway])
  useEffect(() => { let active = true; void gateway.listThreads().then((value) => { if (active) setThreads(value) }).catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : 'Could not load conversations.') }); return () => { active = false } }, [gateway])
  useEffect(() => {
    if (!threadId) return
    const controller = new AbortController()
    void gateway.loadMessages(threadId, controller.signal).then((messages) => { if (!controller.signal.aborted) { setLoaded({ id: threadId, messages }); setError('') } }).catch((cause: unknown) => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : 'Could not load this conversation.') })
    return () => controller.abort()
  }, [gateway, threadId])
  async function create(draft = '') { setCreating(true); setError(''); try { const thread = await gateway.createThread(); setThreads((old) => [thread, ...old]); setOpen(false); navigate(`/chats/${thread.id}`, { state: { draft } }) } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not create conversation.') } finally { setCreating(false) } }
  async function remove(id: string) { try { await gateway.deleteThread(id); setThreads((old) => old.filter((thread) => thread.id !== id)); if (threadId === id) navigate('/chats') } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not delete conversation.') } }
  return <div className="flex h-svh overflow-hidden bg-background">
    {open && <button aria-label="Close sidebar" className="fixed inset-0 z-20 bg-black/20 md:hidden" onClick={() => setOpen(false)} />}
    <aside className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r bg-[#f7f7f5] transition-transform md:relative md:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
      <div className="flex items-center justify-between px-5 py-6"><Link to="/chats" className="flex items-center gap-3 font-semibold tracking-tight"><FileText size={19} strokeWidth={1.6} />Document Analyst</Link><button onClick={() => setOpen(false)} aria-label="Close sidebar" className="md:hidden"><X size={18} /></button></div>
      <button onClick={() => { void create() }} disabled={creating} className="mx-4 flex items-center gap-2 rounded-xl border bg-white px-3 py-2.5 text-sm shadow-sm hover:bg-muted disabled:opacity-50"><Plus size={16} />{creating ? 'Creating…' : 'New conversation'}</button>
      <p className="px-5 pb-3 pt-8 text-[10px] font-medium uppercase tracking-widest text-muted-foreground">Conversations</p>
      <nav className="flex-1 space-y-1 overflow-y-auto px-3">{!threads.length && <p className="px-2 text-xs leading-6 text-muted-foreground">Your research conversations will appear here.</p>}{threads.map((thread) => <div key={thread.id} className={`group flex items-center rounded-lg ${threadId === thread.id ? 'bg-black/5' : 'hover:bg-black/5'}`}><Link to={`/chats/${thread.id}`} onClick={() => setOpen(false)} className="min-w-0 flex-1 truncate px-3 py-3 text-xs">{thread.title || 'New conversation'}</Link><button onClick={() => { void remove(thread.id) }} aria-label={`Delete ${thread.title || 'conversation'}`} className="mr-1 rounded p-2 text-muted-foreground hover:text-destructive md:opacity-0 md:group-hover:opacity-100 focus:opacity-100"><Trash2 size={13} /></button></div>)}</nav>
      <div className="border-t p-4"><p className="text-[10px] uppercase tracking-widest text-muted-foreground">Solomon Capital{gateway.demo ? ' · Demo' : ''}</p><div className="mt-3 flex items-center justify-between gap-2"><span className="truncate text-xs">{email}</span><button aria-label="Sign out" onClick={() => { void Promise.resolve().then(signOut).catch(() => setError('Could not sign out. Try again.')) }} className="rounded p-2 hover:bg-black/5"><LogOut size={15} /></button></div></div>
    </aside>
    <main className="flex min-w-0 flex-1 flex-col"><header className="flex h-16 shrink-0 items-center gap-3 border-b px-5"><button aria-label="Open conversations" onClick={() => setOpen(true)} className="md:hidden"><PanelLeft size={18} /></button><span className="text-xs text-muted-foreground">AI Document Analyst</span><span className="ml-auto rounded-full border px-2.5 py-1 text-[10px] text-muted-foreground">{gateway.demo ? 'Sample preview' : 'SEC filings'}</span></header>
      {error && <p role="alert" className="border-b bg-destructive/5 px-5 py-3 text-xs text-destructive">{error}</p>}
      {threadId ? loaded?.id === threadId ? <Conversation key={threadId} id={threadId} initial={loaded.messages} gateway={gateway} saved={refresh} draft={typeof location.state?.draft === 'string' ? location.state.draft : ''} /> : <p role="status" className="p-10 text-sm text-muted-foreground">{error ? 'Choose another conversation or try again.' : 'Loading conversation…'}</p> : <div className="flex flex-1 items-center justify-center overflow-y-auto p-6"><div className="w-full max-w-2xl"><p className="mb-5 text-[10px] uppercase tracking-[0.2em] text-muted-foreground">Research with a clear source</p><h1 className="text-4xl font-medium leading-tight tracking-tight sm:text-5xl">From filings<br />to understanding.</h1><p className="mt-5 max-w-lg text-sm leading-7 text-muted-foreground">Explore your SEC filings, compare what companies report, and trace answers back to the passages behind them.</p><div className="mt-9 grid gap-3 sm:grid-cols-2">{['What drove NVIDIA’s revenue growth in fiscal 2025?', 'How does Apple describe its Services business?', 'What risks does Microsoft report for cloud services?', 'Compare Amazon’s business segments.'].map((question) => <button key={question} disabled={creating} onClick={() => { void create(question) }} className="rounded-xl border p-4 text-left text-xs leading-6 hover:bg-muted">{question}</button>)}</div>{gateway.demo && <p className="mt-6 text-xs text-muted-foreground">Local UI demo: replies show sample source material, not live analysis.</p>}</div></div>}
    </main>
  </div>
}
