import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '../lib/api'
import type { CorrectionNote } from '../lib/types'
import { StatusTag } from '../components/StatusTag'

export function NotesPage() {
  const queryClient = useQueryClient()
  const notes = useQuery({ queryKey: ['notes'], queryFn: () => api<CorrectionNote[]>('/api/notes') })
  const decide = useMutation({
    mutationFn: (input: { id: string; action: 'approve' | 'reject' }) =>
      api<{ detail: string }>(`/api/notes/${input.id}/${input.action}`, { method: 'POST' }),
    onSuccess: (result, input) => {
      toast.success(result.detail)
      void queryClient.invalidateQueries({ queryKey: ['notes'] })
      if (input.action === 'approve') {
        void queryClient.invalidateQueries({ queryKey: ['tree'] })
      }
    },
    onError: (error) => toast.error(error.message),
  })
  return (
    <>
      <div className="page-heading"><div><h1>Correction notes</h1><p>Review each disputed field and approve the note students should see.</p></div></div>
      {notes.isLoading ? <p className="muted">Loading correction notes…</p> : null}
      {notes.isError ? <p className="error-text">{notes.error.message}</p> : null}
      {notes.data?.length ? (
        <div className="note-grid">
          {notes.data.map((note) => (
            <article className="panel note-card" key={note.id}>
              <header>
                <div><h2>{note.field === 'fee' ? 'Fee correction' : 'Deadline correction'}</h2><p className="muted">Origin: {note.origin_id}</p></div>
                <StatusTag status={note.status} />
              </header>
              <p className="note-copy">{note.text}</p>
              <p><strong>Affected messages:</strong> {note.affected.join(', ')}</p>
              <div className="note-meta">
                <span>State: {note.state}</span><span>Change: {note.change}</span>
              </div>
              {note.decisions?.length ? (
                <details><summary>Decision history ({note.decisions.length})</summary>
                  <ul>{note.decisions.map((decision, index) => <li key={`${decision.action}-${index}`}>{decision.action} · {String(decision.created_at)}</li>)}</ul>
                </details>
              ) : null}
              {note.state === 'draft' && (
                <div className="form-actions">
                  <button type="button" className="button" disabled={decide.isPending} onClick={() => decide.mutate({ id: note.id, action: 'approve' })}>Approve</button>
                  <button type="button" className="button button-secondary" disabled={decide.isPending} onClick={() => decide.mutate({ id: note.id, action: 'reject' })}>Reject</button>
                </div>
              )}
            </article>
          ))}
        </div>
      ) : notes.data && <div className="panel empty-state"><strong>No correction notes</strong>When the tree contains an incorrect or unknown detail, a note will appear here.</div>}
    </>
  )
}
