import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { useSession } from '@/hooks/useSession'
import { AuthPage } from '@/pages/AuthPage'
import { ChatWorkspace } from '@/pages/ChatWorkspace'
import { chatGateway } from '@/lib/chat-gateway'
import { supabase } from '@/lib/supabase'

function App() {
  const { session, error } = useSession()
  if (error) return <main className="flex min-h-svh items-center justify-center p-6"><p role="alert" className="text-sm text-destructive">{error}</p></main>
  if (session === undefined) return <main className="flex min-h-svh items-center justify-center p-6"><p role="status" className="text-sm text-muted-foreground">Loading session…</p></main>

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={session ? <Navigate to="/chats" replace /> : <AuthPage key="login" mode="login" />} />
        <Route path="/signup" element={session ? <Navigate to="/chats" replace /> : <AuthPage key="signup" mode="signup" />} />
        <Route path="/chats/:threadId?" element={session ? <ChatWorkspace key={session.user.id} gateway={chatGateway} email={session.user.email || "Analyst"} signOut={async () => { const { error } = await supabase.auth.signOut({ scope: "local" }); if (error) throw error }} /> : <Navigate to="/login" replace />} />
        <Route path="*" element={<Navigate to={session ? '/chats' : '/login'} replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
