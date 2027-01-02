import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, jsonBody } from '../lib/api'
import type { Group, Scholarship } from '../lib/types'

export function NoticesPage() {
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [fee, setFee] = useState('')
  const [deadline, setDeadline] = useState('')
  const [groupIds, setGroupIds] = useState<string[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [newFee, setNewFee] = useState('')
  const [newDeadline, setNewDeadline] = useState('')
  const groups = useQuery({ queryKey: ['groups'], queryFn: () => api<Group[]>('/api/groups') })
  const scholarships = useQuery({
    queryKey: ['scholarships'],
    queryFn: () => api<Scholarship[]>('/api/scholarships'),
  })
  const publish = useMutation({
    mutationFn: () =>
      api('/api/notices', {
        method: 'POST',
        body: jsonBody({
          scholarship_name: name.trim(),
          fee: Number(fee),
          deadline,
          group_ids: groupIds,
        }),
      }),
    onSuccess: () => {
      toast.success('Notice published.')
      setName('')
      setFee('')
      setDeadline('')
      setGroupIds([])
      void queryClient.invalidateQueries({ queryKey: ['scholarships'] })
      void queryClient.invalidateQueries({ queryKey: ['tree'] })
    },
    onError: (error) => toast.error(error.message),
  })
  const update = useMutation({
    mutationFn: () => {
      const body: { fee?: number; deadline?: string } = {}
      if (newFee !== '') body.fee = Number(newFee)
      if (newDeadline) body.deadline = newDeadline
      return api(`/api/notices/${selectedId}/update`, {
        method: 'POST',
        body: jsonBody(body),
      })
    },
    onSuccess: () => {
      toast.success('Notice updated.')
      setNewFee('')
      setNewDeadline('')
      void queryClient.invalidateQueries({ queryKey: ['scholarships'] })
      void queryClient.invalidateQueries({ queryKey: ['tree'] })
      void queryClient.invalidateQueries({ queryKey: ['notes'] })
    },
    onError: (error) => toast.error(error.message),
  })

  function submitPublish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!groupIds.length) {
      toast.error('Choose at least one target group.')
      return
    }
    publish.mutate()
  }

  function submitUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!newFee && !newDeadline) {
      toast.error('Enter a new fee, a new deadline, or both.')
      return
    }
    update.mutate()
  }

  return (
    <>
      <div className="page-heading">
        <div><h1>Scholarship notices</h1><p>Publish an office record or issue a new version. Old notices stay in the tree.</p></div>
      </div>
      <div className="grid grid-two">
        <section className="panel">
          <h2>Publish notice</h2>
          <form className="form-grid" onSubmit={submitPublish}>
            <div className="field">
              <label htmlFor="scholarship-name">Scholarship name</label>
              <input id="scholarship-name" required value={name} onChange={(event) => setName(event.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="scholarship-fee">Fee (whole rupees)</label>
              <input id="scholarship-fee" type="number" min="0" step="1" required value={fee} onChange={(event) => setFee(event.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="scholarship-deadline">Deadline</label>
              <input id="scholarship-deadline" type="date" required value={deadline} onChange={(event) => setDeadline(event.target.value)} />
            </div>
            <fieldset className="field" style={{ border: 0, padding: 0 }}>
              <legend className="field-label">Target groups</legend>
              {(groups.data ?? []).map((group) => (
                <label key={group.id} className="check-row">
                  <input
                    type="checkbox"
                    checked={groupIds.includes(group.id)}
                    onChange={(event) =>
                      setGroupIds((current) =>
                        event.target.checked
                          ? [...current, group.id]
                          : current.filter((id) => id !== group.id),
                      )
                    }
                  />
                  {group.code} · {group.name}
                </label>
              ))}
            </fieldset>
            <div className="notice-stamp">
              <strong>Official notice preview</strong>
              <p>{name || 'Scholarship name'}</p>
              <p>Fee: ₹{fee || '—'} · Last date: {deadline || '—'}</p>
            </div>
            <button type="submit" className="button" disabled={publish.isPending}>
              {publish.isPending ? 'Publishing…' : 'Publish notice'}
            </button>
          </form>
        </section>
        <section className="panel">
          <h2>Update office record</h2>
          <form className="form-grid" onSubmit={submitUpdate}>
            <div className="field">
              <label htmlFor="update-scholarship">Scholarship</label>
              <select id="update-scholarship" required value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
                <option value="">Choose a scholarship</option>
                {(scholarships.data ?? []).map((item) => (
                  <option key={item.id} value={item.id}>{item.code} · {item.name}</option>
                ))}
              </select>
            </div>
            {scholarships.data?.find((item) => item.id === selectedId) && (
              <p className="muted">
                Current: ₹{scholarships.data.find((item) => item.id === selectedId)?.fee} · deadline {scholarships.data.find((item) => item.id === selectedId)?.deadline}
              </p>
            )}
            <div className="field">
              <label htmlFor="new-fee">New fee (optional)</label>
              <input id="new-fee" type="number" min="0" step="1" value={newFee} onChange={(event) => setNewFee(event.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="new-deadline">New deadline (optional)</label>
              <input id="new-deadline" type="date" value={newDeadline} onChange={(event) => setNewDeadline(event.target.value)} />
            </div>
            <button type="submit" className="button" disabled={update.isPending || !selectedId}>
              {update.isPending ? 'Updating…' : 'Update notice'}
            </button>
          </form>
        </section>
      </div>
      <section className="panel" style={{ marginTop: 16 }}>
        <h2>Published scholarships</h2>
        {(scholarships.data ?? []).length === 0 ? (
          <div className="empty-state"><strong>No notices yet</strong>Publish an official notice to create the first message tree.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Code</th><th>Name</th><th>Version</th><th>Fee</th><th>Deadline</th></tr></thead>
              <tbody>
                {scholarships.data?.map((item) => (
                  <tr key={item.id}><td>{item.code}</td><td>{item.name}</td><td>{item.version}</td><td>₹{item.fee}</td><td>{item.deadline}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
