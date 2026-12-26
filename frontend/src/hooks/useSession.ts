import { useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'
import { supabase } from '@/lib/supabase'

export function useSession() {
  const [session, setSession] = useState<Session | null | undefined>(undefined)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    let receivedEvent = false
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      receivedEvent = true
      if (active) {
        setSession(nextSession)
        setError(null)
      }
    })
    void supabase.auth.getSession().then(({ data, error: sessionError }) => {
      if (!active || receivedEvent) return
      if (sessionError) setError(sessionError.message)
      else setSession(data.session)
    }).catch(() => {
      if (active && !receivedEvent) setError('Could not restore your session. Please reload the page.')
    })
    return () => {
      active = false
      subscription.unsubscribe()
    }
  }, [])

  return { session, error }
}
