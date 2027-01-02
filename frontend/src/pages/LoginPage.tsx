import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { useAuth } from '../lib/auth'

export function LoginPage() {
  const { user, loading, login } = useAuth()
  const navigate = useNavigate()
  const [role, setRole] = useState<'admin' | 'student'>('admin')
  const [loginId, setLoginId] = useState('')
  const [secret, setSecret] = useState('')
  const [pending, setPending] = useState(false)

  useEffect(() => {
    if (!loading && user) {
    navigate(user.role === 'admin' ? '/admin/tree' : '/student/check', { replace: true })
    }
  }, [loading, navigate, user])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    try {
      await login(loginId.trim(), secret, role)
      toast.success('Signed in.')
      navigate(role === 'admin' ? '/admin/tree' : '/student/check', { replace: true })
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Unable to sign in.')
    } finally {
      setPending(false)
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="login-title">
        <div className="brand-mark" aria-hidden="true">F</div>
        <h1 id="login-title">ForwardTrace</h1>
        <p>Check scholarship messages against the college office record.</p>
        <div className="auth-role" aria-label="Choose account type">
          <button type="button" className={role === 'admin' ? 'active' : ''} onClick={() => setRole('admin')}>
            Admin
          </button>
          <button type="button" className={role === 'student' ? 'active' : ''} onClick={() => setRole('student')}>
            Student
          </button>
        </div>
        <form className="form-grid" onSubmit={(event) => void submit(event)}>
          <div className="field">
            <label htmlFor="login-id">{role === 'admin' ? 'Admin username' : 'Student ID'}</label>
            <input
              id="login-id"
              autoComplete="username"
              required
              value={loginId}
              onChange={(event) => setLoginId(event.target.value)}
              placeholder={role === 'admin' ? 'admin' : 'PVG-S001'}
            />
          </div>
          <div className="field">
            <label htmlFor="login-secret">{role === 'admin' ? 'Password' : '6-digit PIN'}</label>
            <input
              id="login-secret"
              type="password"
              autoComplete={role === 'admin' ? 'current-password' : 'off'}
              inputMode={role === 'student' ? 'numeric' : undefined}
              maxLength={role === 'student' ? 6 : undefined}
              required
              value={secret}
              onChange={(event) => setSecret(event.target.value)}
            />
          </div>
          <button className="button" disabled={pending || loading} type="submit">
            {pending ? 'Signing in…' : `Sign in as ${role}`}
          </button>
        </form>
        <p className="muted" style={{ marginTop: 16 }}>
          The checker and message tree work offline.
        </p>
      </section>
    </main>
  )
}
