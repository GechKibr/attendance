import { useQuery } from '@tanstack/react-query'
import { adminApi } from '../api/client'
import { Card, EmptyState, ErrorState, PageHeader, StatusBadge } from '../components/ui'

const configs = {
  '/shifts': ['Shifts & holidays', 'Scheduling configuration and organization holidays.', 'shift'],
  '/leave': ['Leave management', 'Review requests and keep leave decisions moving.', 'leave'],
  '/reports': ['Reports', 'Attendance reporting uses live backend data.', 'report'],
  '/devices': ['Devices', 'Monitor kiosk heartbeat and connection health.', 'device'],
  '/notifications': ['Notifications', 'Approvals, alerts, and workspace activity.', 'notifications'],
  '/audit': ['Audit logs', 'A traceable history of important workspace actions.', 'audit'],
  '/settings': ['Settings', 'Runtime recognition and retention configuration.', 'settings'],
}





export default function OperationsPage({ kind }) {
  const [title, description, type] = configs[kind] || configs['/reports']
  const query = useQuery({
    queryKey: ['operations', type],
    queryFn: () => type === 'notifications' ? adminApi.notifications({ size: 100 }) : type === 'devices' ? adminApi.devices() : type === 'settings' ? adminApi.settings() : type === 'audit' ? adminApi.audit({ size: 100 }) : adminApi.reports({ year: new Date().getFullYear(), month: new Date().getMonth() + 1 }),
    enabled: type !== 'shift' && type !== 'leave',
  })
  return <div><PageHeader eyebrow="WORKSPACE" title={title} description={description} />{type === 'shift' || type === 'leave' ? <Card><EmptyState title={`${title} interface is ready for integration`} description="The backend endpoint is available, but this workspace view is intentionally separated from placeholder data. Use the API client modules to extend this workflow." /></Card> : query.isError ? <ErrorState error={query.error} onRetry={query.refetch} /> : <Card><div className="card-heading"><div><h2>Live data</h2><p className="muted">Loaded from the configured backend.</p></div></div>{query.isLoading ? <div className="table-loading large" /> : Array.isArray(query.data) && query.data.length ? <div className="activity-list">{query.data.slice(0, 20).map((item, index) => <div className="activity-item" key={item.id || item.key || index}><div className="activity-icon">{type === 'notifications' ? '!' : type === 'devices' ? '⌁' : '•'}</div><div><strong>{item.title || item.name || item.key || item.action || `Record ${index + 1}`}</strong><span>{item.body || item.description || item.location || item.entity_type || 'Workspace data'}</span></div>{item.status && <StatusBadge value={item.status} />}</div>)}</div> : <EmptyState title="No live records" description="There is no backend data to display yet." />}</Card>}</div>
}
