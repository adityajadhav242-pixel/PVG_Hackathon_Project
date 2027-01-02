import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '../lib/api'
import type { Group, Scholarship, TreeNode } from '../lib/types'

type PreviewRow = {
  row_number: number
  message_id: string
  parent_id: string
  group: string
  student: string
  edits: Record<string, unknown>
  text: string
  error: string | null
}

type ForwardCsvImporterProps = {
  title?: string
  scholarships?: Scholarship[]
}

export function ForwardCsvImporter({
  title = 'Import forwards from CSV',
  scholarships,
}: ForwardCsvImporterProps) {
  const queryClient = useQueryClient()
  const [csvFile, setCsvFile] = useState<File | null>(null)
  const [previewRows, setPreviewRows] = useState<PreviewRow[] | null>(null)
  const [scholarshipId, setScholarshipId] = useState('')
  const groups = useQuery({
    queryKey: ['groups'],
    queryFn: () => api<Group[]>('/api/groups'),
    enabled: Boolean(scholarships),
  })

  const selectedScholarship =
    scholarships?.find((item) => item.id === scholarshipId) ?? scholarships?.[0]
  const selectedScholarshipId = selectedScholarship?.id ?? ''
  const tree = useQuery({
    queryKey: ['tree', selectedScholarshipId],
    queryFn: () => api<{ nodes: TreeNode[] }>(`/api/tree/${selectedScholarshipId}`),
    enabled: Boolean(selectedScholarshipId),
  })
  const preview = useMutation({
    mutationFn: async () => {
      if (!csvFile) throw new Error('Choose a CSV file first.')
      const form = new FormData()
      form.append('file', csvFile)
      const result = await api<{ rows: PreviewRow[] }>('/api/forwards/csv/preview', {
        method: 'POST',
        body: form,
      })
      return result.rows
    },
    onSuccess: setPreviewRows,
    onError: (error) => toast.error(error.message),
  })
  const importCsv = useMutation({
    mutationFn: async () => {
      if (!csvFile) throw new Error('Choose a CSV file first.')
      const form = new FormData()
      form.append('file', csvFile)
      return api<{ imported: number; rejected: { row: number; reason: string }[] }>('/api/forwards/csv/import', {
        method: 'POST',
        body: form,
      })
    },
    onSuccess: (result) => {
      toast.success(`${result.imported} forward${result.imported === 1 ? '' : 's'} imported.`)
      if (result.rejected.length) {
        toast.error(`${result.rejected.length} row${result.rejected.length === 1 ? '' : 's'} need review.`)
      }
      setPreviewRows(null)
      setCsvFile(null)
      void queryClient.invalidateQueries({ queryKey: ['tree'] })
      void queryClient.invalidateQueries({ queryKey: ['notes'] })
    },
    onError: (error) => toast.error(error.message),
  })

  const officialRoot = tree.data?.nodes.find((node) => node.kind === 'official' && !node.parent_id)
  const groupWithStudent = groups.data?.find((group) => group.members.length > 0)
  const fileInputId = `forwards-csv-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`

  function downloadSample() {
    if (
      !selectedScholarship ||
      selectedScholarship.fee === null ||
      !selectedScholarship.deadline ||
      !officialRoot ||
      !groupWithStudent
    ) {
      toast.error('Choose a scholarship with an office record and at least one group member.')
      return
    }

    const deadline = new Date(`${selectedScholarship.deadline}T00:00:00Z`)
    deadline.setUTCDate(deadline.getUTCDate() + 7)
    const rows = [
      ['message_id', 'parent_id', 'group_id', 'student_id', 'fee', 'deadline', 'text'],
      [
        '',
        officialRoot.message_id,
        groupWithStudent.code,
        groupWithStudent.members[0].login_id,
        String(selectedScholarship.fee + 100),
        '',
        `Sample fee forward for ${selectedScholarship.code}`,
      ],
      [
        '',
        officialRoot.message_id,
        groupWithStudent.code,
        groupWithStudent.members[0].login_id,
        '',
        deadline.toISOString().slice(0, 10),
        `Sample deadline forward for ${selectedScholarship.code}`,
      ],
    ]
    const csv = rows
      .map((row) => row.map((value) => `"${value.replaceAll('"', '""')}"`).join(','))
      .join('\r\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${selectedScholarship.code.toLowerCase()}-forward-sample.csv`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <>
      {scholarships && (
        <section className="panel">
          <h2>Generate a sample forwards CSV</h2>
          <p className="muted">
            Select a scholarship to generate two sample forwards using its official message, an existing group, and an existing student.
          </p>
          <div className="form-actions">
            <label className="field">
              <span className="field-label">Scholarship for sample</span>
              <select value={selectedScholarshipId} onChange={(event) => setScholarshipId(event.target.value)}>
                {(scholarships ?? []).map((scholarship) => (
                  <option key={scholarship.id} value={scholarship.id}>
                    {scholarship.code} · {scholarship.name}
                  </option>
                ))}
              </select>
            </label>
            <button
              className="button button-secondary"
              type="button"
              disabled={
                !selectedScholarship ||
                selectedScholarship.fee === null ||
                !selectedScholarship.deadline ||
                !officialRoot ||
                !groupWithStudent
              }
              onClick={downloadSample}
            >
              Download sample CSV
            </button>
          </div>
          {tree.isLoading && <p className="muted">Loading the selected scholarship tree…</p>}
          {groups.isLoading && <p className="muted">Loading groups and students…</p>}
          {tree.isError && <p className="error-text">{tree.error.message}</p>}
          {groups.isError && <p className="error-text">{groups.error.message}</p>}
        </section>
      )}
      <section className="panel">
        <h2>{title}</h2>
        <p className="muted">
          Required columns: message_id, parent_id, group_id, student_id, fee, deadline, text. Each forward uses its parent message to identify the scholarship. Blank message IDs are assigned on import; blank fields inherit. Use DELETE to mark a field unknown.
        </p>
        <div className="field">
          <label htmlFor={fileInputId}>CSV file</label>
          <input
            id={fileInputId}
            type="file"
            accept=".csv,text/csv"
            onChange={(event) => {
              setCsvFile(event.target.files?.[0] ?? null)
              setPreviewRows(null)
            }}
          />
        </div>
        <div className="form-actions">
          <button
            className="button button-secondary"
            type="button"
            disabled={!csvFile || preview.isPending}
            onClick={() => preview.mutate()}
          >
            {preview.isPending ? 'Checking rows…' : 'Preview CSV'}
          </button>
          <button
            className="button"
            type="button"
            disabled={!previewRows?.length || importCsv.isPending}
            onClick={() => importCsv.mutate()}
          >
            {importCsv.isPending ? 'Importing…' : 'Import rows'}
          </button>
        </div>
        {previewRows && (
          <div className="table-wrap" style={{ marginTop: 18 }}>
            <table>
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Message</th>
                  <th>Parent</th>
                  <th>Group</th>
                  <th>Student</th>
                  <th>Edits</th>
                  <th>Validation</th>
                </tr>
              </thead>
              <tbody>
                {previewRows.map((row) => (
                  <tr key={row.row_number}>
                    <td>{row.row_number}</td>
                    <td>{row.message_id || 'Assigned on import'}</td>
                    <td>{row.parent_id || '—'}</td>
                    <td>{row.group}</td>
                    <td>{row.student}</td>
                    <td>{JSON.stringify(row.edits)}</td>
                    <td>
                      {row.error
                        ? <span className="error-text">{row.error}</span>
                        : <span className="success-text">Ready</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
