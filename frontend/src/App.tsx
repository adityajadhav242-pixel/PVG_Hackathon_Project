import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { toast, Toaster } from 'sonner'
import { lazy, Suspense, useMemo, useState } from 'react'
import { AuthProvider, useAuth } from './lib/auth'
import { LoginPage } from './pages/LoginPage'
import { NoticesPage } from './pages/NoticesPage'
import { ForwardsPage } from './pages/ForwardsPage'
import { PeoplePage } from './pages/PeoplePage'
import { NotesPage } from './pages/NotesPage'
import { ReportsPage } from './pages/ReportsPage'
import { StudentCheckPage } from './pages/StudentCheckPage'
import { StudentMessagesPage } from './pages/StudentMessagesPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { Assistant } from './components/Assistant'

const TreePage = lazy(() => import('./pages/TreePage').then((module) => ({ default: module.TreePage })))
import { api, jsonBody } from './lib/api'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Bell,
  BookOpenCheck,
  Building2,
  FileText,
  GitBranch,
  LogOut,
  MessageSquareText,
  Users,
} from 'lucide-react'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
})

function HomeRedirect() {
  const { user, loading } = useAuth()
  if (loading) return <p className="loading-page">Loading your workspace…</p>
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={user.role === 'admin' ? '/admin/tree' : '/student/check'} replace />
}

function Protected({ role }: { role: 'admin' | 'student' }) {
  const { user, loading, error } = useAuth()
  if (loading) return <p className="loading-page">Loading your workspace…</p>
  if (error) return <main className="error-page"><h1>Could not load the workspace</h1><p>{error}</p></main>
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== role) {
    return <Navigate to={user.role === 'admin' ? '/admin/tree' : '/student/check'} replace />
  }
  return <Workspace />
}

function Workspace() {
  const { user, logout } = useAuth()
  const queryClient = useQueryClient()
  const settings = useQuery({
    queryKey: ['settings'],
    queryFn: () => api<{ offline_mode: boolean; simulator_running: boolean }>('/api/settings'),
  })
  const toggleOffline = useMutation({
    mutationFn: (offlineMode: boolean) =>
      api('/api/settings/offline', {
        method: 'PUT',
        body: jsonBody({ offline_mode: offlineMode }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['settings'] })
    },
  })
  const [menuOpen, setMenuOpen] = useState(false)
  const items = useMemo(
    () =>
      user?.role === 'admin'
        ? [
            { to: '/admin/tree', label: 'Tree', icon: GitBranch },
            { to: '/admin/notices', label: 'Notices', icon: Building2 },
            { to: '/admin/forwards', label: 'Forwards', icon: FileText },
            { to: '/admin/people', label: 'People', icon: Users },
            { to: '/admin/notes', label: 'Notes', icon: BookOpenCheck },
            { to: '/admin/reports', label: 'Reports', icon: Bell },
            { to: '/admin/documents', label: 'Documents', icon: FileText },
          ]
        : [
            { to: '/student/check', label: 'Check a message', icon: BookOpenCheck },
            { to: '/student/messages', label: 'My messages', icon: MessageSquareText },
          ],
    [user?.role],
  )
  if (!user) return null

  return (
    <div className="app-shell">
      <header className="topbar">
        <button
          className="menu-toggle"
          type="button"
          aria-expanded={menuOpen}
          aria-label="Toggle navigation"
          onClick={() => setMenuOpen((open) => !open)}
        >
          ☰
        </button>
        <a className="brand" href={user.role === 'admin' ? '/admin/tree' : '/student/check'}>
          <span className="brand-mark">F</span>
          <span>ForwardTrace<small>Scholarship message desk</small></span>
        </a>
        <div className="topbar-actions">
          <span className={`live-badge ${settings.data?.offline_mode ? 'is-offline' : ''}`}>
            <span className="status-dot" />
            {settings.data?.offline_mode ? 'Offline mode' : 'Core ready offline'}
          </span>
          {user.role === 'admin' && (
            <label className="switch-label">
              <input
                type="checkbox"
                checked={settings.data?.offline_mode ?? false}
                disabled={toggleOffline.isPending || settings.isLoading}
                onChange={(event) => toggleOffline.mutate(event.target.checked)}
              />
              <span>AI offline</span>
            </label>
          )}
          <span className="user-chip">{user.name}</span>
          <button
            type="button"
            className="icon-button"
            aria-label="Sign out"
            title="Sign out"
            onClick={() =>
              void logout()
                .then(() => queryClient.clear())
                .catch((error: unknown) => {
                  toast.error(error instanceof Error ? error.message : 'Unable to sign out.')
                })
            }
          >
            <LogOut size={18} />
          </button>
        </div>
      </header>
      {toggleOffline.isError && <p className="inline-error">{toggleOffline.error.message}</p>}
      <div className="workspace">
        <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
          <p className="sidebar-label">{user.role === 'admin' ? 'Office workspace' : 'Student workspace'}</p>
          <nav aria-label="Main navigation">
            {items.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                onClick={() => setMenuOpen(false)}
              >
                <Icon size={18} aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
          <div className="sidebar-foot">
            <span className="status-icon status-correct">✓</span>
            <span><strong>Private by college</strong><small>Only your college’s records</small></span>
          </div>
        </aside>
        <main className="main-content"><Outlet /></main>
      </div>
      <Assistant
        userId={user.id}
        role={user.role}
      />
    </div>
  )
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<HomeRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/admin" element={<Protected role="admin" />}>
        <Route index element={<Navigate to="tree" replace />} />
        <Route path="tree" element={<Suspense fallback={<p className="loading-page">Loading scholarship tree…</p>}><TreePage /></Suspense>} />
        <Route path="notices" element={<NoticesPage />} />
        <Route path="forwards" element={<ForwardsPage />} />
        <Route path="people" element={<PeoplePage />} />
        <Route path="notes" element={<NotesPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="documents" element={<DocumentsPage />} />
      </Route>
      <Route path="/student" element={<Protected role="student" />}>
        <Route index element={<Navigate to="check" replace />} />
        <Route path="check" element={<StudentCheckPage />} />
        <Route path="messages" element={<StudentMessagesPage />} />
      </Route>
      <Route path="*" element={<HomeRedirect />} />
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
          <Toaster position="top-right" richColors />
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
