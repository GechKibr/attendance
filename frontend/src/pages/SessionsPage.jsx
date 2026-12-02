import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { LogOut, Monitor, Smartphone } from 'lucide-react'
import { authApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader } from '../components/ui'
import { useAuthStore } from '../store/authStore'

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function RevokeModal({ session, onClose }) {
  const queryClient = useQueryClient()
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => authApi.revokeSession(session.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auth', 'sessions'] })
      onClose()
    },
    onError: (err) => setError(getErrorMessage(err)),
  })
  return (
    <Modal open title="Revoke session" onClose={!mutation.isPending ? onClose : undefined}>
      <div className="confirm-content">
        <p>
          Revoke the session started on <strong>{formatDate(session.created_at)}</strong>?
          {session.user_agent && <> (Browser: {session.user_agent})</>}
          {' '}The user will be signed out immediately.
        </p>
        {error && <div className="form-error">{error}</div>}
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>Cancel</Button>
          <Button variant="danger" loading={mutation.isPending} onClick={() => mutation.mutate()}>
            <LogOut size={15} />
            Revoke session
          </Button>
        </div>
      </div>
    </Modal>
  )
}

export default function SessionsPage() {
  const user = useAuthStore((state) => state.user)
  const [revoking, setRevoking] = useState(null)
  const { data: sessions = [], isLoading, error, refetch } = useQuery({
    queryKey: ['auth', 'sessions'],
    queryFn: authApi.sessions,
    enabled: Boolean(user?.is_superuser),
  })

  if (!user?.is_superuser) {
    return (
      <Card>
        <EmptyState
          title="Administrator access required"
          description="Session management is restricted to superusers."
        />
      </Card>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="Security"
        title="Active Sessions"
        description="Review and revoke active user sessions across the workspace."
        action={
          <Button variant="secondary" onClick={() => refetch()}>
            Refresh
          </Button>
        }
      />
      <Card>
        {isLoading ? (
          <div className="table-loading large" />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : sessions.length === 0 ? (
          <EmptyState
            title="No active sessions"
            description="There are no active sessions to display."
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Session ID</th>
                  <th>User</th>
                  <th>Created</th>
                  <th>Last activity</th>
                  <th>Expires</th>
                  <th>Client</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {sessions.map((session) => (
                  <tr key={session.id}>
                    <td>
                      <span className="table-subtext">#{session.id}</span>
                    </td>
                    <td>
                      <strong>{session.username || session.user?.username || `User #${session.user_id}`}</strong>
                    </td>
                    <td>{formatDate(session.created_at)}</td>
                    <td>{formatDate(session.last_activity_at || session.updated_at)}</td>
                    <td>{formatDate(session.expires_at)}</td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        {session.user_agent?.toLowerCase().includes('mobile') ? (
                          <Smartphone size={14} className="muted" />
                        ) : (
                          <Monitor size={14} className="muted" />
                        )}
                        <span className="table-subtext" style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                          {session.ip_address || session.user_agent || '—'}
                        </span>
                      </div>
                    </td>
                    <td>
                      <Button variant="ghost" style={{ color: 'var(--red)' }} onClick={() => setRevoking(session)}>
                        <LogOut size={15} />
                        Revoke
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {revoking && <RevokeModal session={revoking} onClose={() => setRevoking(null)} />}
    </>
  )
}
