import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Edit3, RotateCcw, Save } from 'lucide-react'
import { adminApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, PageHeader, SearchBox } from '../components/ui'
import { useAuthStore } from '../store/authStore'

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

// Inline editor row for a single setting
function SettingRow({ setting }) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(String(setting.value ?? ''))
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  // Reset draft if the row is not editing and setting value changes externally
  useEffect(() => {
    if (!editing) setDraft(String(setting.value ?? ''))
  }, [setting.value, editing])

  const mutation = useMutation({
    mutationFn: () => adminApi.updateSetting(setting.key, draft),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['admin', 'Settings'] })
      setEditing(false)
      setError('')
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    },
    onError: (err) => setError(getErrorMessage(err)),
  })

  function cancel() {
    setDraft(String(setting.value ?? ''))
    setEditing(false)
    setError('')
  }

  const isBoolean = setting.value === true || setting.value === false || draft === 'true' || draft === 'false'

  return (
    <tr>
      <td>
        <strong style={{ fontFamily: 'monospace', fontSize: 13 }}>{setting.key}</strong>
        {setting.description && (
          <span className="table-subtext">{setting.description}</span>
        )}
      </td>
      <td>{setting.value_type || setting.type || '—'}</td>
      <td>
        {editing ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            {isBoolean ? (
              <select
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                style={{ minWidth: 100 }}
              >
                <option value="true">true</option>
                <option value="false">false</option>
              </select>
            ) : (
              <input
                autoFocus
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                style={{ minWidth: 180 }}
              />
            )}
            {error && <span className="form-error" style={{ fontSize: 12 }}>{error}</span>}
          </div>
        ) : (
          <span style={{ fontFamily: 'monospace', fontSize: 13 }}>
            {String(setting.value ?? '—')}
          </span>
        )}
      </td>
      <td>{setting.group || setting.category || '—'}</td>
      <td>{formatDate(setting.updated_at)}</td>
      <td>
        <div className="table-actions">
          {editing ? (
            <>
              <Button variant="ghost" onClick={cancel} disabled={mutation.isPending}>
                <RotateCcw size={14} />
                Cancel
              </Button>
              <Button loading={mutation.isPending} onClick={() => mutation.mutate()}>
                <Save size={14} />
                Save
              </Button>
            </>
          ) : (
            <Button variant="ghost" onClick={() => setEditing(true)}>
              {saved ? <Check size={14} style={{ color: 'var(--green)' }} /> : <Edit3 size={14} />}
              {saved ? 'Saved' : 'Edit'}
            </Button>
          )}
        </div>
      </td>
    </tr>
  )
}

export default function SettingsPage() {
  const user = useAuthStore((state) => state.user)
  const [search, setSearch] = useState('')
  const [groupFilter, setGroupFilter] = useState('')

  const { data: settings = [], isLoading, error, refetch } = useQuery({
    queryKey: ['admin', 'Settings'],
    queryFn: adminApi.settings,
    enabled: Boolean(user?.is_superuser || user?.permissions?.includes('settings:read')),
  })

  const groups = useMemo(() => {
    const seen = new Set()
    settings.forEach((s) => {
      const g = s.group || s.category
      if (g) seen.add(g)
    })
    return [...seen].sort()
  }, [settings])

  const filtered = useMemo(() => {
    const q = search.toLowerCase()
    return settings.filter((s) => {
      const matchesSearch = !q || `${s.key} ${s.description || ''} ${s.value ?? ''}`.toLowerCase().includes(q)
      const matchesGroup = !groupFilter || (s.group || s.category) === groupFilter
      return matchesSearch && matchesGroup
    })
  }, [settings, search, groupFilter])

  const canView = user?.is_superuser || user?.permissions?.includes('settings:read')
  if (!canView) {
    return (
      <Card>
        <EmptyState
          title="Access restricted"
          description="You need settings:read permission to view workspace settings."
        />
      </Card>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="Workspace"
        title="Settings"
        description="Runtime configuration for recognition, retention, and workspace behaviour."
      />
      <Card>
        <div className="toolbar user-toolbar">
          <SearchBox value={search} onChange={setSearch} placeholder="Search by key or description…" />
          {groups.length > 0 && (
            <select value={groupFilter} onChange={(e) => setGroupFilter(e.target.value)}>
              <option value="">All groups</option>
              {groups.map((g) => (
                <option key={g} value={g}>{g}</option>
              ))}
            </select>
          )}
          <span className="muted">{filtered.length} setting{filtered.length !== 1 ? 's' : ''}</span>
        </div>

        {isLoading ? (
          <div className="table-loading large" />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No settings found"
            description={search || groupFilter ? 'Try clearing the search or group filter.' : 'No settings are configured.'}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Key</th>
                  <th>Type</th>
                  <th>Value</th>
                  <th>Group</th>
                  <th>Last updated</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((setting) => (
                  <SettingRow key={setting.key} setting={setting} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}
