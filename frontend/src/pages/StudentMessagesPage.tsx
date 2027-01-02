import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { StudentMessage } from '../lib/types'
import { StatusTag } from '../components/StatusTag'

export function StudentMessagesPage() {
  const messages = useQuery({
    queryKey: ['my-messages'],
    queryFn: () => api<StudentMessage[]>('/api/messages/mine'),
  })
  return (
    <>
      <div className="page-heading"><div><h1>My group messages</h1><p>Messages shown here belong to groups you are a member of.</p></div></div>
      {messages.isLoading ? <p className="muted">Loading your messages…</p> : null}
      {messages.isError ? <p className="error-text">{messages.error.message}</p> : null}
      {messages.data?.length ? (
        <div className="message-list">
          {messages.data.map((message) => (
            <article key={`${message.message_id}-${message.group}`} className="message-card">
              <header><strong>{message.message_id} · {message.group ?? 'Official notice'}</strong><span>From {message.sender ?? 'College office'}</span></header>
              <p>{message.text || 'No message text was supplied.'}</p>
              <div className="form-actions" style={{ marginTop: 12 }}>
                <StatusTag status={message.status.fee ?? 'unknown'} />
                <span>Fee</span>
                <StatusTag status={message.status.deadline ?? 'unknown'} />
                <span>Deadline</span>
              </div>
              {message.notes.length > 0 && (
                <div className="student-note-list">
                  <strong>Approved correction notes</strong>
                  {message.notes.map((note) => <p key={note.id}>{note.text}</p>)}
                </div>
              )}
            </article>
          ))}
        </div>
      ) : messages.data && (
        <div className="panel empty-state"><strong>No group messages yet</strong>When your groups receive a scholarship notice, it will appear here.</div>
      )}
    </>
  )
}
