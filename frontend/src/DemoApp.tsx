import { useState } from 'react'
import type { FormEvent } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Button } from '@/components/ui/button'

const email = 'demo@solomon.local'
const password = 'Demo123!'
const storageKey = 'analyst-local-demo'

export default function DemoApp() {
  const [signedIn, setSignedIn] = useState(() => sessionStorage.getItem(storageKey) === 'signed-in')
  const [error, setError] = useState('')

  function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (String(form.get('email')).trim() !== email || form.get('password') !== password) {
      setError('Incorrect demo email or password.')
      return
    }
    sessionStorage.setItem(storageKey, 'signed-in')
    setError('')
    setSignedIn(true)
  }

  function logout() {
    sessionStorage.removeItem(storageKey)
    setSignedIn(false)
  }

  const loginPage = <main className="flex min-h-svh items-center justify-center p-5">
    <section className="w-full max-w-md rounded-2xl border p-8">
      <p className="text-center text-xs uppercase tracking-widest text-muted-foreground">Solomon Capital · Local demo</p>
      <h1 className="mt-4 text-center text-2xl font-semibold">Sign in</h1>
      <p className="mt-2 text-center text-sm text-muted-foreground">Preview AI Document Analyst without an account.</p>
      <form onSubmit={login} className="mt-7 space-y-5">
        <div><label htmlFor="email" className="text-sm font-medium">Email</label><input id="email" name="email" type="email" autoComplete="username" required className="mt-2 h-11 w-full rounded-lg border px-3 text-sm" /></div>
        <div><label htmlFor="password" className="text-sm font-medium">Password</label><input id="password" name="password" type="password" autoComplete="current-password" required className="mt-2 h-11 w-full rounded-lg border px-3 text-sm" /></div>
        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        <Button type="submit" className="h-11 w-full">Sign in</Button>
      </form>
      <p className="mt-5 text-center text-xs leading-6 text-muted-foreground">Demo: <code>{email}</code><br />Password: <code>{password}</code></p>
    </section>
  </main>

  const accountPage = <main className="mx-auto min-h-svh max-w-5xl px-5 py-8">
    <header className="flex items-center justify-between"><span className="text-xs uppercase tracking-widest text-muted-foreground">Solomon Capital · Local demo</span><Button variant="outline" onClick={logout}>Sign out</Button></header>
    <div className="mx-auto max-w-3xl pt-24 text-center">
      <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">AI Document Analyst</h1>
      <p className="mt-6 text-sm text-muted-foreground">Signed in as {email}</p>
      <section className="mt-10 rounded-2xl border p-8"><h2 className="text-xl font-semibold">Local preview</h2><p className="mt-3 text-sm leading-6 text-muted-foreground">You’re using a sample account. Backend verification and database access are unavailable in this preview.</p></section>
    </div>
  </main>

  return <BrowserRouter><Routes>
    <Route path="/login" element={signedIn ? <Navigate to="/chats" replace /> : loginPage} />
    <Route path="/chats" element={signedIn ? accountPage : <Navigate to="/login" replace />} />
    <Route path="*" element={<Navigate to={signedIn ? '/chats' : '/login'} replace />} />
  </Routes></BrowserRouter>
}
