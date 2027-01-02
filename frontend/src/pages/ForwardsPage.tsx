import { useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, jsonBody } from '../lib/api'
import type { Group } from '../lib/types'
import { ForwardCsvImporter } from '../components/ForwardCsvImporter'

type Choice = 'keep' | 'change' | 'delete'

export function ForwardsPage() {
  const client = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const [tab, setTab] = useState<'manual' | 'csv'>('manual')
  const [parent, setParent] = useState(() => searchParams.get('parent') ?? '')
  const [groupId, setGroupId] = useState('')
  const [studentId, setStudentId] = useState('')
  const [feeChoice, setFeeChoice] = useState<Choice>('keep')
  const [fee, setFee] = useState('')
  const [deadlineChoice, setDeadlineChoice] = useState<Choice>('keep')
  const [deadline, setDeadline] = useState('')
  const [text, setText] = useState('')
  useEffect(() => {
    const reportMessageId = searchParams.get('parent')
    if (!reportMessageId) return
    setSearchParams({}, { replace: true })
  }, [searchParams, setSearchParams])
  const groups = useQuery({ queryKey: ['groups'], queryFn: () => api<Group[]>('/api/groups') })
  const students = useQuery({
    queryKey: ['students'],
    queryFn: () => api<{ id: string; login_id: string; name: string }[]>('/api/students'),
  })
  const createForward = useMutation({
    mutationFn: () => {
      const edits: Record<string, number | string | null> = {}
      if (feeChoice === 'delete') edits.fee = null
      if (feeChoice === 'change') edits.fee = Number(fee)
      if (deadlineChoice === 'delete') edits.deadline = null
      if (deadlineChoice === 'change') edits.deadline = deadline
      return api('/api/forwards', {
        method: 'POST',
        body: jsonBody({ parent_id: parent.trim(), target_group_id: groupId, student_id: studentId, edits, text }),
      })
    },
    onSuccess: () => {
      toast.success('Forward added to the tree.')
      setParent('')
      setText('')
      void client.invalidateQueries({ queryKey: ['tree'] })
      void client.invalidateQueries({ queryKey: ['notes'] })
    },
    onError: (error) => toast.error(error.message),
  })
  function submitManual(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (feeChoice === 'change' && !fee) return toast.error('Enter the changed fee.')
    if (deadlineChoice === 'change' && !deadline) return toast.error('Enter the changed deadline.')
    createForward.mutate()
  }

  return (
    <>
      <div className="page-heading"><div><h1>Forwards</h1><p>Add a student forward or preview a CSV before importing it.</p></div></div>
      <div className="tabs" role="tablist" aria-label="Forward input type">
        <button className={`tab ${tab === 'manual' ? 'active' : ''}`} role="tab" aria-selected={tab === 'manual'} onClick={() => setTab('manual')}>Manual</button>
        <button className={`tab ${tab === 'csv' ? 'active' : ''}`} role="tab" aria-selected={tab === 'csv'} onClick={() => setTab('csv')}>CSV</button>
      </div>
      {tab === 'manual' ? (
        <section className="panel">
          <h2>Add a forward</h2>
          <form className="form-grid" onSubmit={submitManual}>
            <div className="grid grid-two">
              <div className="field"><label htmlFor="parent-id">Source message ID</label><input id="parent-id" required value={parent} onChange={(event) => setParent(event.target.value)} placeholder="M2" /></div>
              <div className="field"><label htmlFor="forward-group">Target group</label><select id="forward-group" required value={groupId} onChange={(event) => setGroupId(event.target.value)}><option value="">Choose a group</option>{groups.data?.map((group) => <option key={group.id} value={group.id}>{group.code} · {group.name}</option>)}</select></div>
              <div className="field"><label htmlFor="forward-student">Student sender</label><select id="forward-student" required value={studentId} onChange={(event) => setStudentId(event.target.value)}><option value="">Choose a student</option>{students.data?.map((student) => <option key={student.id} value={student.login_id}>{student.login_id} · {student.name}</option>)}</select></div>
            </div>
            <div className="grid grid-two">
              <FieldEdit label="Fee" choice={feeChoice} setChoice={setFeeChoice} value={fee} setValue={setFee} type="number" />
              <FieldEdit label="Deadline" choice={deadlineChoice} setChoice={setDeadlineChoice} value={deadline} setValue={setDeadline} type="date" />
            </div>
            <div className="field"><label htmlFor="forward-text">Optional message text</label><textarea id="forward-text" value={text} onChange={(event) => setText(event.target.value)} placeholder="Leave blank to generate text from the structured fields." /></div>
            <button className="button" type="submit" disabled={createForward.isPending}>{createForward.isPending ? 'Adding…' : 'Add forward'}</button>
          </form>
        </section>
      ) : (
        <ForwardCsvImporter />
      )}
    </>
  )
}

function FieldEdit({
  label,
  choice,
  setChoice,
  value,
  setValue,
  type,
}: {
  label: string
  choice: Choice
  setChoice: (choice: Choice) => void
  value: string
  setValue: (value: string) => void
  type: 'number' | 'date'
}) {
  return (
    <div className="field">
      <label htmlFor={`${label}-choice`}>{label}</label>
      <select id={`${label}-choice`} value={choice} onChange={(event) => setChoice(event.target.value as Choice)}>
        <option value="keep">Keep source value</option>
        <option value="change">Change value</option>
        <option value="delete">Delete (unknown)</option>
      </select>
      {choice === 'change' && <input aria-label={`Changed ${label.toLowerCase()}`} type={type} required min={type === 'number' ? 0 : undefined} step={type === 'number' ? 1 : undefined} value={value} onChange={(event) => setValue(event.target.value)} />}
    </div>
  )
}
