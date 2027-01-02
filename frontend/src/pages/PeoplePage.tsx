import { useState, type FormEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, jsonBody } from '../lib/api'
import type { Group } from '../lib/types'

type Student = { id: string; login_id: string; name: string }

export function PeoplePage() {
  const queryClient = useQueryClient()
  const [studentName, setStudentName] = useState('')
  const [groupName, setGroupName] = useState('')
  const [issuedStudent, setIssuedStudent] = useState<{ login_id: string; name: string; pin: string } | null>(null)
  const [membership, setMembership] = useState<Record<string, string>>({})
  const students = useQuery({ queryKey: ['students'], queryFn: () => api<Student[]>('/api/students') })
  const groups = useQuery({ queryKey: ['groups'], queryFn: () => api<Group[]>('/api/groups') })
  const createStudent = useMutation({
    mutationFn: () => api<{ login_id: string; name: string; pin: string }>('/api/students', {
      method: 'POST',
      body: jsonBody({ name: studentName.trim() }),
    }),
    onSuccess: (student) => {
      setIssuedStudent(student)
      setStudentName('')
      toast.success('Student account created. Copy the PIN now; it is shown only once.')
      void queryClient.invalidateQueries({ queryKey: ['students'] })
    },
    onError: (error) => toast.error(error.message),
  })
  const createGroup = useMutation({
    mutationFn: () => api('/api/groups', { method: 'POST', body: jsonBody({ name: groupName.trim() }) }),
    onSuccess: () => {
      setGroupName('')
      toast.success('Group created.')
      void queryClient.invalidateQueries({ queryKey: ['groups'] })
    },
    onError: (error) => toast.error(error.message),
  })
  const changeMember = useMutation({
    mutationFn: (input: { groupId: string; studentId: string; action: 'add' | 'remove' }) =>
      api(`/api/groups/${input.groupId}/members`, {
        method: input.action === 'add' ? 'POST' : 'DELETE',
        body: jsonBody({ student_id: input.studentId }),
      }),
    onSuccess: () => {
      toast.success('Group membership updated.')
      void queryClient.invalidateQueries({ queryKey: ['groups'] })
    },
    onError: (error) => toast.error(error.message),
  })

  function submitStudent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    createStudent.mutate()
  }
  function submitGroup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    createGroup.mutate()
  }

  return (
    <>
      <div className="page-heading"><div><h1>People and groups</h1><p>Create student accounts and manage which class groups they belong to.</p></div></div>
      <div className="grid grid-two">
        <section className="panel">
          <h2>Add student</h2>
          <form className="form-actions" onSubmit={submitStudent}>
            <label className="field" style={{ flex: 1 }}><span className="field-label">Student name</span><input required value={studentName} onChange={(event) => setStudentName(event.target.value)} /></label>
            <button type="submit" className="button" disabled={createStudent.isPending}>{createStudent.isPending ? 'Adding…' : 'Add student'}</button>
          </form>
          {issuedStudent && (
            <div className="one-time-secret" role="status">
              <strong>Show this PIN once</strong>
              <p>{issuedStudent.name} · {issuedStudent.login_id}</p>
              <code>{issuedStudent.pin}</code>
              <button type="button" className="button button-secondary button-small" onClick={() => setIssuedStudent(null)}>Dismiss</button>
            </div>
          )}
        </section>
        <section className="panel">
          <h2>Add group</h2>
          <form className="form-actions" onSubmit={submitGroup}>
            <label className="field" style={{ flex: 1 }}><span className="field-label">Group name</span><input required value={groupName} onChange={(event) => setGroupName(event.target.value)} /></label>
            <button type="submit" className="button" disabled={createGroup.isPending}>{createGroup.isPending ? 'Adding…' : 'Add group'}</button>
          </form>
        </section>
      </div>
      <section className="panel" style={{ marginTop: 16 }}>
        <h2>Student accounts</h2>
        {students.isLoading ? <p className="muted">Loading students…</p> : null}
        {students.data?.length ? (
          <div className="table-wrap">
            <table><thead><tr><th>Student ID</th><th>Name</th></tr></thead>
              <tbody>{students.data.map((student) => <tr key={student.id}><td>{student.login_id}</td><td>{student.name}</td></tr>)}</tbody>
            </table>
          </div>
        ) : <div className="empty-state"><strong>No student accounts yet</strong>Add a student to create a sign-in ID and one-time PIN.</div>}
      </section>
      <section className="panel" style={{ marginTop: 16 }}>
        <h2>Groups and membership</h2>
        {groups.data?.length ? (
          <div className="group-grid">
            {groups.data.map((group) => {
              const selectedStudent = membership[group.id] ?? ''
              const memberIds = new Set(group.members.map((member) => member.login_id))
              const availableStudents = (students.data ?? []).filter((student) => !memberIds.has(student.login_id))
              return (
                <article className="group-card" key={group.id}>
                  <h3>{group.code} · {group.name}</h3>
                  {group.members.length ? (
                    <ul>{group.members.map((member) => (
                      <li key={member.id}>
                        <span>{member.name} <small>{member.login_id}</small></span>
                        <button className="button button-danger button-small" type="button" onClick={() => changeMember.mutate({ groupId: group.id, studentId: member.login_id, action: 'remove' })}>Remove</button>
                      </li>
                    ))}</ul>
                  ) : <p className="muted">No members yet.</p>}
                  <div className="form-actions">
                    <select aria-label={`Choose a student for ${group.code}`} value={selectedStudent} onChange={(event) => setMembership((current) => ({ ...current, [group.id]: event.target.value }))}>
                      <option value="">Choose student</option>
                      {availableStudents.map((student) => <option key={student.id} value={student.login_id}>{student.login_id} · {student.name}</option>)}
                    </select>
                    <button className="button button-secondary button-small" type="button" disabled={!selectedStudent || changeMember.isPending} onClick={() => changeMember.mutate({ groupId: group.id, studentId: selectedStudent, action: 'add' })}>Add member</button>
                  </div>
                </article>
              )
            })}
          </div>
        ) : <div className="empty-state"><strong>No groups yet</strong>Create a group to target scholarship notices.</div>}
      </section>
    </>
  )
}
