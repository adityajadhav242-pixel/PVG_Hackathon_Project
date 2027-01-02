import { useEffect, useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MessageCircle, Send, X } from 'lucide-react'
import { api, jsonBody } from '../lib/api'

type Turn = {
  user_text: string
  reply_text: string
  tools_used: string[]
  created_at: string
}
type ChatResponse = { session_id: string; reply: string; tools_used: string[] }

const suggestedQuestions = {
  admin: [
    'What is the official fee and deadline for Scholarship S1?',
    'Which demo messages have changed scholarship details?',
    'How many students and groups are in the demo data?',
  ],
  student: [
    'What is the official fee and deadline for Scholarship S1?',
    "Is message M3's fee correct?",
    'What should I do if a forwarded message looks wrong?',
  ],
}

export function Assistant({
  userId,
  role,
}: {
  userId: string
  role: 'admin' | 'student'
}) {
  const queryClient = useQueryClient()
  const storageKey = `forwardtrace-chat-session:${userId}`
  const [sessionId, setSessionId] = useState(
    () => sessionStorage.getItem(storageKey) ?? crypto.randomUUID(),
  )
  const [message, setMessage] = useState('')
  const [open, setOpen] = useState(false)
  useEffect(() => {
    sessionStorage.setItem(storageKey, sessionId)
  }, [sessionId, storageKey])

  const history = useQuery({
    queryKey: ['chat-history', userId, sessionId],
    queryFn: () => api<Turn[]>(`/api/ai/chat/${encodeURIComponent(sessionId)}`),
    enabled: open,
  })
  const send = useMutation({
    mutationFn: (text: string) =>
      api<ChatResponse>('/api/ai/chat', {
        method: 'POST',
        body: jsonBody({ session_id: sessionId, message: text }),
      }),
    onSuccess: () => {
      setMessage('')
      void queryClient.invalidateQueries({ queryKey: ['chat-history', userId, sessionId] })
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = message.trim()
    if (text && !send.isPending) send.mutate(text)
  }

  function startNewChat() {
    setSessionId(crypto.randomUUID())
    setMessage('')
  }

  return (
    <>
      <button
        className="assistant-launcher"
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open scholarship assistant"
      >
        <MessageCircle size={19} />
        <span>Assistant</span>
      </button>
      {open && (
        <div className="assistant-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setOpen(false)
        }}>
          <aside className="assistant-drawer" aria-label="Scholarship assistant">
            <header className="assistant-header">
              <div><strong>Scholarship assistant</strong><small>Fixed demo answers · works offline</small></div>
              <div className="form-actions">
                <button className="button button-secondary button-small" type="button" onClick={startNewChat}>New chat</button>
                <button className="icon-button" type="button" aria-label="Close assistant" onClick={() => setOpen(false)}><X size={18} /></button>
              </div>
            </header>
            <div className="assistant-messages" aria-live="polite">
              {history.isLoading && <p className="muted">Loading chat history…</p>}
              {history.isError && <p className="error-text">{history.error.message}</p>}
              {history.data?.map((turn, index) => (
                <div className="assistant-turn" key={`${turn.created_at}-${index}`}>
                  <div className="assistant-user-message">{turn.user_text}</div>
                  <div className="assistant-reply">
                    <p>{turn.reply_text}</p>
                    <small>
                      {turn.tools_used.includes('hardcoded-demo')
                        ? 'Hardcoded demo response'
                        : `Checked: ${turn.tools_used.length ? turn.tools_used.join(', ') : 'no data tools called'}`}
                    </small>
                  </div>
                </div>
              ))}
              {send.isPending && <p className="assistant-thinking">Preparing demo answer…</p>}
              {!history.isLoading && !history.data?.length && (
                <p className="muted">Choose one of the fixed demo questions, or type it below.</p>
              )}
              {suggestedQuestions[role].map((prompt) => (
                <button
                  className="button button-secondary button-small"
                  key={prompt}
                  type="button"
                  onClick={() => setMessage(prompt)}
                >
                  {prompt}
                </button>
              ))}
              {send.isError && <p className="error-text">{send.error.message}</p>}
            </div>
            <form className="assistant-compose" onSubmit={submit}>
              <textarea
                aria-label="Your question"
                placeholder="Type one of the suggested questions…"
                value={message}
                maxLength={4000}
                onChange={(event) => setMessage(event.target.value)}
                disabled={send.isPending}
              />
              <button className="button" type="submit" disabled={!message.trim() || send.isPending} aria-label="Send question">
                <Send size={17} /> Send
              </button>
            </form>
          </aside>
        </div>
      )}
    </>
  )
}
