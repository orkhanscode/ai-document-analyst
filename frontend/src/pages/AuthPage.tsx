import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { supabase } from '@/lib/supabase'

export function AuthPage({ mode }: { mode: 'login' | 'signup' }) {
  const signup = mode === 'signup'
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const email = String(values.get('email') ?? '').trim()
    const password = String(values.get('password') ?? '')
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const result = signup
        ? await supabase.auth.signUp({ email, password })
        : await supabase.auth.signInWithPassword({ email, password })
      if (result.error) throw result.error
      if (signup && !result.data.session) setNotice('Check your email to confirm your account, then sign in.')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to sign in. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  const inputClass = 'h-11 w-full rounded-lg border border-input bg-background px-3 text-sm outline-none transition focus:border-ring focus:ring-2 focus:ring-ring/30 disabled:opacity-60'

  return (
    <main className="flex min-h-svh items-center justify-center px-5 py-12">
      <section className="w-full max-w-md rounded-2xl border bg-card p-6 sm:p-8" aria-labelledby="auth-title">
        <header className="mb-7 text-center">
          <p className="mb-3 text-xs font-medium uppercase tracking-[0.16em] text-muted-foreground">Solomon Capital</p>
          <h1 id="auth-title" className="text-2xl font-semibold tracking-tight">{signup ? 'Create an account' : 'Sign in'}</h1>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">Use your email and password to access AI Document Analyst.</p>
        </header>
        <form onSubmit={submit} className="space-y-5" aria-busy={busy}>
          <div className="space-y-2">
            <label htmlFor="email" className="block text-sm font-medium">Email</label>
            <input className={inputClass} id="email" name="email" type="email" autoComplete="email" placeholder="you@example.com" required disabled={busy} />
          </div>
          <div className="space-y-2">
            <label htmlFor="password" className="block text-sm font-medium">Password</label>
            <input className={inputClass} id="password" name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} minLength={signup ? 8 : undefined} required disabled={busy} />
            {signup && <p className="text-xs text-muted-foreground">Use at least 8 characters.</p>}
          </div>
          {error && <p role="alert" className="rounded-lg bg-destructive/5 p-3 text-sm text-destructive">{error}</p>}
          {notice && <p role="status" className="rounded-lg bg-muted p-3 text-sm">{notice}</p>}
          <Button type="submit" className="h-11 w-full" disabled={busy}>{busy ? 'Please wait…' : signup ? 'Create account' : 'Sign in'}</Button>
        </form>
        <p className="mt-5 text-center text-sm text-muted-foreground">
          {signup ? 'Already have an account? ' : 'Need an account? '}
          <Link className="font-medium text-foreground underline-offset-4 hover:underline" to={signup ? '/login' : '/signup'}>{signup ? 'Sign in' : 'Sign up'}</Link>
        </p>
      </section>
    </main>
  )
}
