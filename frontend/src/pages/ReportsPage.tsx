import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { api } from '../lib/api'

type Report = {
  id: string
  student_id: string
  message_id: string
  fields: string[]
  comment: string
  state: string
  created_at: string
}
type Student = { id: string; login_id: string; name: string }

export function ReportsPage() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const reports = useQuery({ queryKey: ['reports'], queryFn: () => api<Report[]>('/api/reports') })
  const students = useQuery({ queryKey: ['students'], queryFn: () => api<Student[]>('/api/students') })
  const update = useMutation({
    mutationFn: (input: { id: string; action: 'accept' | 'dismiss'; message_id: string }) =>
      api(`/api/reports/${input.id}/${input.action}`, { method: 'POST' }),
    onSuccess: (_, input) => {
      toast.success('Report reviewed.')
      void queryClient.invalidateQueries({ queryKey: ['reports'] })
      if (input.action === 'accept') {
        navigate(`/admin/forwards?parent=${encodeURIComponent(input.message_id)}`)
      }
    },
    onError: (error) => toast.error(error.message),
  })
  const names = new Map((students.data ?? []).map((student) => [student.id, student]))
  return (
    <>
      <div className="page-heading"><div><h1>Student reports</h1><p>Review reports before deciding whether to add a correction to the tree.</p></div></div>
      {reports.isLoading ? <p className="muted">Loading reports…</p> : null}
      {reports.isError ? <p className="error-text">{reports.error.message}</p> : null}
      {reports.data?.length ? (
        <section className="panel table-wrap">
          <table>
            <thead><tr><th>Student</th><th>Message</th><th>Fields</th><th>Comment</th><th>State</th><th>Action</th></tr></thead>
            <tbody>{reports.data.map((report) => (
              <tr key={report.id}>
                <td>{names.get(report.student_id)?.login_id ?? report.student_id}</td>
                <td>{report.message_id}</td><td>{report.fields.join(', ')}</td><td>{report.comment || '—'}</td>
                <td>{report.state}</td>
                <td>{report.state === 'open' ? <div className="form-actions">
                  <button className="button button-small" type="button" disabled={update.isPending} onClick={() => update.mutate({ id: report.id, action: 'accept', message_id: report.message_id })}>Accept &amp; add correction</button>
                  <button className="button button-secondary button-small" type="button" disabled={update.isPending} onClick={() => update.mutate({ id: report.id, action: 'dismiss', message_id: report.message_id })}>Dismiss</button>
                </div> : 'Reviewed'}</td>
              </tr>
            ))}</tbody>
          </table>
        </section>
      ) : reports.data && <div className="panel empty-state"><strong>No reports yet</strong>Student reports will appear here.</div>}
    </>
  )
}
