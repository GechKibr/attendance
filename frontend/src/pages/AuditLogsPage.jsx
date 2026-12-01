import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Eye } from 'lucide-react'
import { adminApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox } from '../components/ui'
import { useAuthStore } from '../store/authStore'

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function JsonBlock({ data }) {
  if (data == null) return <span className="muted">—</span>
  const text = typeof data === 'string' ? data : JSON.stringify(data, null, 2)
  return (
    <pre style={{
      background: 'var(--surface)',
      border: '1px solid var(--line)',
      borderRadius: 6,
      padding: '10px 12px',
      fontSize: 12,
      overflow: 'auto',
      maxHeight: 260,
      whiteSpace: 'pre-wrap',
      wordBreak: 'break-word',
      margin: 0,
    }}>
      {text}
    </pre>
  )
}

function AuditDetail({ log, onClose }) {
  return (
    <Modal open title="Audit log detail" onClose={onClose}>
      <div className="detail-grid">
        <div><span className="muted">Log ID</span><strong>#{log.id}</strong></div>
        <div><span className="muted">Action</span><strong>{log.action || '—'}</strong></div>
        <div><span className="muted">Entity type</span><strong>{log.entity_type || '—'}</strong></div>
        <div><span className="muted">Entity ID</span><strong>{log.entity_id ?? '—'}</strong></div>
        <div><span className="muted">Actor</span><strong>{log.actor || log.user?.username || `User #${log.user_id}` || '—'}</strong></div>
        <div><span className="muted">IP address</span><strong>{log.ip_address || '—'}</strong></div>
        <div><span className="muted">Timestamp</span><strong>{formatDate(log.created_at || log.timestamp)}</strong></div>
        <div><span className="muted">Status</span><strong>{log.status || '—'}</strong></div>
      </div>
      {(log.old_value != null || log.new_value != null || log.changes != null) && (
        <div style={{ marginTop: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
          {log.old_value != null && (
            <div>
              <span className="muted" style={{ fontSize: 12, display: 'block', marginBottom: 4 }}>Before</span>
              <JsonBlock data={log.old_value} />
            </div>
          )}
          {log.new_value != null && (
            <div>
              <span className="muted" style={{ fontSize: 12, display: 'block', marginBottom: 4 }}>After</span>
              <JsonBlock data={log.new_value} />
            </div>
          )}
          {log.changes != null && (
            <div>
              <span className="muted" style={{ fontSize: 12, display: 'block', marginBottom: 4 }}>Changes</span>
              <JsonBlock data={log.changes} />
            </div>
          )}
        </div>
      )}
      {log.description && (
        <p style={{ marginTop: 12, fontSize: 13, color: 'var(--muted)' }}>{log.description}</p>
      )}
    </Modal>
  )
}

const PAGE_SIZE = 50

export default function AuditLogsPage() {
  const user = useAuthStore((state) => state.user)
  const [search, setSearch] = useState('')
  const [entityType, setEntityType] = useState('')
  const [action, setAction] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(0)
  const [selected, setSelected] = useState(null)

  const params = {
    size: PAGE_SIZE,
    page: page + 1,
    ...(entityType && { entity_type: entityType }),
    ...(action && { action }),
    ...(startDate && { start_date: startDate }),
    ...(endDate && { end_date: endDate }),
  }

  const { data: logs = [], isLoading, error, refetch } = useQuery({
    queryKey: ['audit', 'logs', params],
    queryFn: () => adminApi.audit(params),
    enabled: Boolean(user?.is_superuser || user?.permissions?.includes('audit:read')),
  })

  const filtered = search
    ? logs.filter((log) =>
        `${log.action || ''} ${log.entity_type || ''} ${log.actor || log.user?.username || ''} ${log.description || ''}`
          .toLowerCase()
          .includes(search.toLowerCase()),
      )
    : logs

  const canView = user?.is_superuser || user?.permissions?.includes('audit:read')
  if (!canView) {
    return (
      <Card>
        <EmptyState
          title="Access restricted"
          description="You need audit:read permission to view audit logs."
        />
      </Card>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="WORKSPACE"
        title="Audit Logs"
        description="A traceable history of important actions across the workspace."
      />
      <Card>
        <div className="toolbar user-toolbar">
          <SearchBox value={search} onChange={setSearch} placeholder="Search action, entity, or actor…" />
          <input
            type="text"
            placeholder="Entity type (e.g. employee)"
            value={entityType}
            onChange={(e) => { setEntityType(e.target.value); setPage(0) }}
            style={{ minWidth: 160 }}
          />
          <input
            type="text"
            placeholder="Action (e.g. create)"
            value={action}
            onChange={(e) => { setAction(e.target.value); setPage(0) }}
            style={{ minWidth: 140 }}
          />
          <label className="filter-field">
            From
            <input
              type="date"
              value={startDate}
              onChange={(e) => { setStartDate(e.target.value); setPage(0) }}
            />
          </label>
          <label className="filter-field">
            To
            <input
              type="date"
              value={endDate}
              onChange={(e) => { setEndDate(e.target.value); setPage(0) }}
            />
          </label>
          <Button
            variant="ghost"
            onClick={() => { setSearch(''); setEntityType(''); setAction(''); setStartDate(''); setEndDate(''); setPage(0) }}
          >
            Reset
          </Button>
        </div>

        {isLoading ? (
          <div className="table-loading large" />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No audit logs"
            description="No log entries match your current filters."
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Timestamp</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Entity type</th>
                  <th>Entity ID</th>
                  <th>IP address</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((log, index) => (
                  <tr key={log.id ?? index}>
                    <td><span className="table-subtext">#{log.id}</span></td>
                    <td>{formatDate(log.created_at || log.timestamp)}</td>
                    <td>
                      <strong>{log.actor || log.user?.username || (log.user_id ? `User #${log.user_id}` : '—')}</strong>
                    </td>
                    <td>
                      <span className={`status status-${String(log.action || '').toLowerCase().replace(/[^a-z0-9]/g, '-')}`}>
                        {log.action || '—'}
                      </span>
                    </td>
                    <td>{log.entity_type || '—'}</td>
                    <td>{log.entity_id ?? '—'}</td>
                    <td><span className="table-subtext">{log.ip_address || '—'}</span></td>
                    <td>
                      <Button variant="ghost" onClick={() => setSelected(log)}>
                        <Eye size={15} />
                        View
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="pagination">
          <Button variant="secondary" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
            Previous
          </Button>
          <span className="muted">Page {page + 1}</span>
          <Button variant="secondary" disabled={logs.length < PAGE_SIZE} onClick={() => setPage((p) => p + 1)}>
            Next
          </Button>
        </div>
      </Card>

      {selected && <AuditDetail log={selected} onClose={() => setSelected(null)} />}
    </>
  )
}
