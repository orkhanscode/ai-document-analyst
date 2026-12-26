import { useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'
import { supabase } from '@/lib/supabase'

type VerifiedUser = { id: string; email: string }
type Verification = { status: 'loading' } | { status: 'success'; user: VerifiedUser } | { status: 'error'; message: string }

export function AccountPage({ session }: { session: Session }) {
  const [verification, setVerification] = useState<Verification>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const [signingOut, setSigningOut] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    void api.get<VerifiedUser>('/me', controller.signal).then((user) => {
      if (!controller.signal.aborted) setVerification({ status: 'success', user })
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setVerification({ status: 'error', message: cause instanceof Error ? cause.message : 'Could not verify your session.' })
    })
    return () => controller.abort()
  }, [session.access_token, attempt])

  async function signOut() {
    setSigningOut(true)
    setError(null)
    try {
      const { error } = await supabase.auth.signOut({ scope: 'local' })
      if (error) throw error
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not sign out. Please try again.')
    } finally {
      setSigningOut(false)
    }
  }

  return (
    <main className="mx-auto min-h-svh max-w-5xl px-5 py-6 sm:px-10 sm:py-10">
      <header className="flex items-center justify-between gap-4">
        <p className="text-xs font-medium uppercase tracking-[0.16em] text-muted-foreground">Solomon Capital</p>
        <Button variant="outline" disabled={signingOut} onClick={signOut}>{signingOut ? 'Signing out…' : 'Sign out'}</Button>
      </header>
      {error && <p role="alert" className="mt-4 text-sm text-destructive">{error}</p>}
      <div className="mx-auto max-w-3xl pt-14 text-center sm:pt-24">
        <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">AI Document Analyst</h1>
        <p className="mt-6 break-words text-sm text-muted-foreground">Signed in as <span className="text-foreground">{session.user.email}</span></p>
        <section className="mt-10 rounded-2xl border bg-card p-6 sm:p-8" aria-labelledby="check-title">
          <h2 id="check-title" className="text-xl font-semibold tracking-tight">Backend auth check</h2>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">This calls <code className="rounded bg-muted px-2 py-1 font-mono text-foreground">GET /me</code> with your Supabase token.</p>
          <div className="mt-5 text-sm" aria-live="polite">
            {verification.status === 'loading' && <p role="status" className="text-muted-foreground">Verifying your session…</p>}
            {verification.status === 'success' && <><p className="font-medium">Backend verified {verification.user.email}</p><p className="mt-2 break-all font-mono text-xs text-muted-foreground">{verification.user.id}</p></>}
            {verification.status === 'error' && <><p role="alert" className="text-destructive">{verification.message}</p><Button variant="outline" className="mt-4" onClick={() => { setVerification({ status: 'loading' }); setAttempt((value) => value + 1) }}>Try again</Button></>}
          </div>
        </section>
      </div>
    </main>
  )
}
