import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, Check, Clipboard, Edit3, Eye, Plus, Server, Trash2, Wifi, WifiOff } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { devicesApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatusBadge } from '../components/ui'
import { PermissionGate } from '../components/ProtectedRoute'

const emptyForm = { name: '', location: '', app_version: '', active: true }

function formatDate(value) {
  if (!value) return 'Never'
  return new Date(value).toLocaleString()
}

function deviceStatus(device) {
  if (!device.active) return 'inactive'
  if (!device.last_seen_at) return 'never-seen'
  return Date.now() - new Date(device.last_seen_at).getTime() <= 10 * 60 * 1000 ? 'online' : 'offline'
}

function DeviceEditor({ device, onClose, onCreated }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState(device ? {
    name: device.name,
    location: device.location || '',
    app_version: device.app_version || '',
    active: device.active,
  } : emptyForm)
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      const payload = {
        name: values.name.trim(),
        location: values.location.trim() || null,
        app_version: values.app_version.trim() || null,
        ...(device ? { active: values.active } : { active: values.active }),
      }
      if (!payload.name) throw new Error('Device name is required.')
      return device ? devicesApi.update(device.id, payload) : devicesApi.create(payload)
    },
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
      if (!device) onCreated?.(result)
      onClose()
    },
    onError: (nextError) => setError(getErrorMessage(nextError)),
  })
  return <Modal open title={device ? 'Edit device' : 'Register device'} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">Device name<input autoFocus required maxLength={100} value={values.name} onChange={(event) => setValues({ ...values, name: event.target.value })} /></label>
      <label>Location<input maxLength={200} value={values.location} onChange={(event) => setValues({ ...values, location: event.target.value })} placeholder="Optional" /></label>
      <label>App version<input maxLength={30} value={values.app_version} onChange={(event) => setValues({ ...values, app_version: event.target.value })} placeholder="Optional" /></label>
      <label className="check-label full-span"><input type="checkbox" checked={values.active} onChange={(event) => setValues({ ...values, active: event.target.checked })} /> Active device</label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{device ? 'Save changes' : 'Register device'}</Button></div>
    </form>
  </Modal>
}

function ApiKeyModal({ result, onClose }) {
  const [copied, setCopied] = useState(false)
  const [copyError, setCopyError] = useState('')
  async function copyKey() {
    try {
      await navigator.clipboard.writeText(result.api_key)
      setCopied(true)
      setCopyError('')
    } catch {
      setCopyError('Copy was blocked by the browser. Select the key and copy it manually.')
    }
  }
  return <Modal open title="Device registered" onClose={onClose}>
    <div className="device-secret">
      <div className="device-secret-warning"><strong>Copy this device key now.</strong><span>It will not be shown again. Configure it securely on the kiosk computer; it is not stored in this browser.</span></div>
      <code>{result.api_key}</code>
      <Button variant="secondary" onClick={copyKey}>{copied ? <><Check size={16} />Copied</> : <><Clipboard size={16} />Copy device key</>}</Button>
      {copyError && <div className="form-error">{copyError}</div>}
      <div className="modal-actions"><Button onClick={onClose}>Done</Button></div>
    </div>
  </Modal>
}

function DeleteDeviceModal({ device, onClose, onDeleted }) {
  const queryClient = useQueryClient()
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => devicesApi.delete(device.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
      onDeleted?.(`"${device.name}" was permanently deleted.`)
      onClose()
    },
    onError: (err) => {
      const statusCode = err?.response?.status
      if (statusCode === 409) {
        setError(
          getErrorMessage(err) ||
            'This device cannot be deleted because it has linked records. Deactivate it instead.',
        )
      } else {
        setError(getErrorMessage(err))
      }
    },
  })

  return (
    <Modal open title="Delete device" onClose={!mutation.isPending ? onClose : undefined}>
      <div className="confirm-content">
        <p>
          Permanently delete <strong>{device.name}</strong>
          {device.location ? ` (${device.location})` : ''}?{' '}
          This action cannot be undone.
        </p>
        <p className="muted" style={{ fontSize: 12 }}>Device ID: #{device.id}</p>
        {error && (
          <div className="form-error">
            {error}
            {error.toLowerCase().includes('cannot be deleted') && (
              <span>{' '}Use the <strong>Edit</strong> action to deactivate the device instead.</span>
            )}
          </div>
        )}
        <div className="modal-actions">
          <Button
            type="button"
            variant="secondary"
            onClick={onClose}
            disabled={mutation.isPending}
          >
            Cancel
          </Button>
          <Button
            variant="danger"
            loading={mutation.isPending}
            onClick={() => { setError(''); mutation.mutate() }}
          >
            <Trash2 size={15} />
            Delete device
          </Button>
        </div>
      </div>
    </Modal>
  )
}

function DeviceDetails({ deviceId, onEdit, onDelete }) {
  const device = useQuery({ queryKey: ['devices', deviceId], queryFn: () => devicesApi.get(deviceId) })
  const heartbeats = useQuery({ queryKey: ['devices', deviceId, 'heartbeats'], queryFn: () => devicesApi.heartbeats(deviceId) })
  if (device.isLoading) return <Card><div className="table-loading" /></Card>
  if (device.isError) return <Card><ErrorState error={device.error} onRetry={device.refetch} /></Card>
  const current = device.data
  return <div className="device-details-layout">
    <Card>
      <div className="card-heading">
        <div><p className="eyebrow" style={{ margin: 0, marginBottom: 4 }}>Device Details</p><h2 style={{ margin: 0 }}>{current.name}</h2></div>
        <div className="table-actions">
          <Button variant="secondary" onClick={() => onEdit(current)}><Edit3 size={15} />Edit</Button>
          <Button variant="danger" onClick={() => onDelete(current)}><Trash2 size={15} />Delete</Button>
        </div>
      </div>
      <div className="detail-grid">
        <div><span className="muted">Status</span><strong><StatusBadge value={deviceStatus(current)} /></strong></div>
        <div><span className="muted">Device ID</span><strong>#{current.id}</strong></div>
        <div><span className="muted">Location</span><strong>{current.location || '—'}</strong></div>
        <div><span className="muted">App version</span><strong>{current.app_version || '—'}</strong></div>
        <div><span className="muted">Last heartbeat</span><strong>{formatDate(current.last_seen_at)}</strong></div>
        <div><span className="muted">Registered</span><strong>{formatDate(current.created_at)}</strong></div>
      </div>
    </Card>
    <Card>
      <div className="card-heading"><div><h2>Heartbeat history</h2><p className="muted">Latest device connection reports.</p></div><Activity size={19} className="muted" /></div>
      {heartbeats.isLoading ? <div className="table-loading" /> : heartbeats.isError ? <ErrorState error={heartbeats.error} onRetry={heartbeats.refetch} /> : heartbeats.data?.length ? <div className="table-wrap"><table><thead><tr><th>Received</th><th>IP address</th><th>CPU</th><th>Latency</th><th>Queued</th></tr></thead><tbody>{heartbeats.data.map((heartbeat) => <tr key={heartbeat.id}><td>{formatDate(heartbeat.received_at)}</td><td>{heartbeat.ip_address || '—'}</td><td>{heartbeat.cpu_percent == null ? '—' : `${heartbeat.cpu_percent}%`}</td><td>{heartbeat.avg_latency_ms == null ? '—' : `${heartbeat.avg_latency_ms} ms`}</td><td>{heartbeat.queued_offline_events}</td></tr>)}</tbody></table></div> : <EmptyState title="No heartbeats yet" description="The kiosk has not reported a heartbeat." />}
    </Card>
  </div>
}

export default function DevicesPage() {
  const { deviceId } = useParams()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [editor, setEditor] = useState(null)
  const [created, setCreated] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [successMsg, setSuccessMsg] = useState('')
  const devices = useQuery({ queryKey: ['devices'], queryFn: devicesApi.list })
  const filtered = useMemo(() => (devices.data || []).filter((device) => {
    const matchesSearch = `${device.name} ${device.location || ''} ${device.app_version || ''}`.toLowerCase().includes(search.toLowerCase())
    const matchesStatus = statusFilter === 'all' || (statusFilter === 'active' ? device.active : !device.active)
    return matchesSearch && matchesStatus
  }), [devices.data, search, statusFilter])

  function openEditor(device) {
    setEditor(device || {})
  }

  function handleDeleted(msg) {
    setSuccessMsg(msg)
    setTimeout(() => setSuccessMsg(''), 5000)
  }

  if (deviceId) {
    return <>
      <PageHeader eyebrow="Devices" title="Device details" description="Review connection health and recent kiosk heartbeats." action={<Button variant="secondary" onClick={() => navigate('/devices')}>Back to devices</Button>} />
      <PermissionGate permission="device:manage" fallback={<Card><EmptyState title="Device management access required" description="Your account does not have permission to view device details." /></Card>}>
        {successMsg && <div className="form-error" style={{ background: 'var(--success-soft)', color: 'var(--success)', border: '1px solid rgba(22,163,74,.2)', marginBottom: 16 }}>{successMsg}</div>}
        <DeviceDetails
          deviceId={Number(deviceId)}
          onEdit={(device) => setEditor(device)}
          onDelete={(device) => setDeleting(device)}
        />
      </PermissionGate>
      {editor && <DeviceEditor device={editor.id ? editor : null} onClose={() => setEditor(null)} />}
      {deleting && (
        <DeleteDeviceModal
          device={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={(msg) => { handleDeleted(msg); navigate('/devices') }}
        />
      )}
    </>
  }

  return <PermissionGate permission="device:manage" fallback={<Card><EmptyState title="Device management access required" description="Your account does not have permission to view registered devices." /></Card>}>
    <PageHeader eyebrow="Operations" title="Devices" description="Register kiosks and monitor their connection health." action={<Button onClick={() => openEditor(null)}><Plus size={17} />Register device</Button>} />
    {successMsg && <div className="form-error" style={{ background: 'var(--success-soft)', color: 'var(--success)', border: '1px solid rgba(22,163,74,.2)', marginBottom: 16 }}>{successMsg}</div>}
    <div className="stats-grid device-stats">
      <Card className="stat-card"><div className="stat-icon"><Server size={19} /></div><div><span className="muted">Registered</span><strong>{devices.data?.length ?? '—'}</strong></div></Card>
      <Card className="stat-card"><div className="stat-icon green"><Wifi size={19} /></div><div><span className="muted">Active</span><strong>{devices.data?.filter((device) => device.active).length ?? '—'}</strong></div></Card>
      <Card className="stat-card"><div className="stat-icon amber"><WifiOff size={19} /></div><div><span className="muted">Inactive</span><strong>{devices.data?.filter((device) => !device.active).length ?? '—'}</strong></div></Card>
    </div>
    <Card>
      <div className="toolbar device-toolbar">
        <SearchBox value={search} onChange={setSearch} placeholder="Search by name, location, or version" />
        <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
          <option value="all">All statuses</option>
          <option value="active">Active only</option>
          <option value="inactive">Inactive only</option>
        </select>
      </div>
      {devices.isLoading ? <div className="table-loading large" /> : devices.isError ? <ErrorState error={devices.error} onRetry={devices.refetch} /> : filtered.length ? (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Device</th><th>Location</th><th>Status</th><th>Last heartbeat</th><th>App version</th><th>Actions</th></tr></thead>
            <tbody>
              {filtered.map((device) => (
                <tr key={device.id}>
                  <td><strong>{device.name}</strong><span className="table-subtext">ID #{device.id}</span></td>
                  <td>{device.location || '—'}</td>
                  <td><StatusBadge value={deviceStatus(device)} /></td>
                  <td>{formatDate(device.last_seen_at)}</td>
                  <td>{device.app_version || '—'}</td>
                  <td>
                    <div className="table-actions">
                      <Button variant="ghost" onClick={() => navigate(`/devices/${device.id}`)}><Eye size={15} />View</Button>
                      <Button variant="ghost" onClick={() => openEditor(device)}><Edit3 size={15} />Edit</Button>
                      <Button variant="ghost" style={{ color: 'var(--red)' }} onClick={() => setDeleting(device)}><Trash2 size={15} />Delete</Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <EmptyState title={search || statusFilter !== 'all' ? 'No matching devices' : 'No devices registered'} description={search || statusFilter !== 'all' ? 'Try changing your search or status filter.' : 'Register the first attendance kiosk to begin monitoring it.'} />}
    </Card>
    {editor && <DeviceEditor device={editor.id ? editor : null} onClose={() => setEditor(null)} onCreated={setCreated} />}
    {created && <ApiKeyModal result={created} onClose={() => setCreated(null)} />}
    {deleting && (
      <DeleteDeviceModal
        device={deleting}
        onClose={() => setDeleting(null)}
        onDeleted={handleDeleted}
      />
    )}
  </PermissionGate>
}
