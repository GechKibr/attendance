import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCheck } from 'lucide-react'
import { adminApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, PageHeader, StatusBadge } from '../components/ui'

/* Notifications is the only real "operations" page still in use */
export default function OperationsPage({ kind }) {
  if (kind === '/notifications') return <NotificationsPage />
  /* Fallback for any other kind that might still be routed here */
  return (
    <div>
      <PageHeader eyebrow="Workspace" title="Operations" description="Workspace operations." />
      <Card>
        <EmptyState title="Page not found" description="This page has been moved or is not yet available." />
      </Card>
    </div>
  )
}

function NotificationsPage() {
  const queryClient = useQueryClient()

  const { data: notifications = [], isLoading, error, refetch } = useQuery({
    queryKey: ['notifications', 'all'],
    queryFn: () => adminApi.notifications({ size: 100 }),
  })

  const markRead = useMutation({
    mutationFn: (id) => adminApi.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  return (
    <div>
      <PageHeader
        eyebrow="Workspace"
        title="Notifications"
        description="Approvals, alerts, and workspace activity."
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
        ) : notifications.length === 0 ? (
          <EmptyState
            title="No notifications"
            description="You are all caught up. New notifications will appear here."
          />
        ) : (
          <div className="notification-list">
            {notifications.map((n) => (
              <div className="notification-item" key={n.id} style={{ gap: 14 }}>
                <div
                  className="notification-bullet"
                  style={{ opacity: n.read_at ? 0.25 : 1, flexShrink: 0 }}
                />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <strong style={{ fontSize: 14 }}>{n.title}</strong>
                  {n.body && (
                    <span style={{ fontSize: 13, display: 'block', marginTop: 2 }}>
                      {n.body}
                    </span>
                  )}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 4 }}>
                    {n.type && <StatusBadge value={n.type} />}
                    <small style={{ color: 'var(--text-muted)', fontSize: 11.5 }}>
                      {new Date(n.created_at).toLocaleString(undefined, {
                        month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
                      })}
                    </small>
                    {n.read_at && (
                      <small style={{ color: 'var(--text-faint)', fontSize: 11 }}>
                        Read {new Date(n.read_at).toLocaleDateString()}
                      </small>
                    )}
                  </div>
                </div>
                {!n.read_at && (
                  <Button
                    variant="ghost"
                    onClick={() => markRead.mutate(n.id)}
                    loading={markRead.isPending && markRead.variables === n.id}
                    style={{ flexShrink: 0 }}
                  >
                    <CheckCheck size={15} />
                    Mark read
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}
