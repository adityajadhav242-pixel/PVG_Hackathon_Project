import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '../lib/api'
import type { Scholarship } from '../lib/types'
import { ForwardCsvImporter } from '../components/ForwardCsvImporter'

type DocumentRow = {
  id: string
  scholarship_code: string
  filename: string
  mime: string
  warning: string | null
  expires_at: string | null
  created_at: string
}

export function DocumentsPage() {
  const queryClient = useQueryClient()
  const [scholarshipId, setScholarshipId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const scholarships = useQuery({
    queryKey: ['scholarships'],
    queryFn: () => api<Scholarship[]>('/api/scholarships'),
  })
  const documents = useQuery({
    queryKey: ['documents'],
    queryFn: () => api<DocumentRow[]>('/api/documents'),
  })
  const upload = useMutation({
    mutationFn: async () => {
      if (!file || !scholarshipId) throw new Error('Choose a scholarship and document.')
      const form = new FormData()
      form.append('scholarship_id', scholarshipId)
      form.append('file', file)
      return api<DocumentRow>('/api/documents', { method: 'POST', body: form })
    },
    onSuccess: (document) => {
      toast.success(document.warning ?? 'Document saved and checked.')
      setFile(null)
      void queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: (error) => toast.error(error.message),
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    upload.mutate()
  }

  const warnings = documents.data?.filter((document) => document.warning) ?? []
  return (
    <>
      <div className="page-heading"><div><h1>Scholarship documents</h1><p>Keep source files local and optionally check them against the office record.</p></div></div>
      {warnings.length > 0 && (
        <section className="document-warnings" aria-label="Document warnings">
          <strong>{warnings.length} document{warnings.length === 1 ? '' : 's'} need attention</strong>
          {warnings.map((document) => <p key={document.id}>{document.filename}: {document.warning}</p>)}
        </section>
      )}
      <section className="panel">
        <h2>Add a document</h2>
        <form className="form-grid" onSubmit={submit}>
          <div className="field">
            <label htmlFor="document-scholarship">Scholarship</label>
            <select id="document-scholarship" required value={scholarshipId} onChange={(event) => setScholarshipId(event.target.value)}>
              <option value="">Choose a scholarship</option>
              {scholarships.data?.map((scholarship) => <option key={scholarship.id} value={scholarship.id}>{scholarship.code} · {scholarship.name}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="document-file">PDF, PNG, JPG, or UTF-8 TXT (max 20 MB)</label>
            <input id="document-file" type="file" accept=".pdf,.png,.jpg,.jpeg,.txt,application/pdf,image/png,image/jpeg,text/plain" required onChange={(event) => setFile(event.target.files?.[0] ?? null)} />
          </div>
          <button className="button" type="submit" disabled={!file || !scholarshipId || upload.isPending}>
            {upload.isPending ? 'Saving document…' : 'Save document'}
          </button>
        </form>
      </section>
      {scholarships.data && (
        <div style={{ display: 'grid', gap: 16, marginTop: 16 }}>
          <ForwardCsvImporter
            title="Import scholarship forwards from CSV"
            scholarships={scholarships.data}
          />
        </div>
      )}
      <section className="panel table-wrap" style={{ marginTop: 16 }}>
        <h2>Stored documents</h2>
        {documents.isLoading && <p className="muted">Loading documents…</p>}
        {documents.isError && <p className="error-text">{documents.error.message}</p>}
        {documents.data?.length ? (
          <table>
            <thead><tr><th>Scholarship</th><th>Filename</th><th>Type</th><th>AI file expiry</th><th>Warning</th></tr></thead>
            <tbody>{documents.data.map((document) => (
              <tr key={document.id}>
                <td>{document.scholarship_code}</td><td>{document.filename}</td><td>{document.mime}</td>
                <td>{document.expires_at ? new Date(document.expires_at).toLocaleString() : 'Local only'}</td>
                <td>{document.warning ?? 'No differences found.'}</td>
              </tr>
            ))}</tbody>
          </table>
        ) : documents.data && <div className="empty-state"><strong>No documents yet</strong>Upload a source file to start.</div>}
      </section>
      <p className="muted document-privacy">Students cannot download these files. When online AI is enabled, uploaded documents can be checked against the office record.</p>
    </>
  )
}
