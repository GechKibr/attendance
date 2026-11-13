import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit3, KeyRound, Plus, Users } from 'lucide-react'
import { adminApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox } from '../components/ui'
import { useAuthStore } from '../store/authStore'

const configs = {
  departments: {
    title: 'Departments', description: 'Organize employees into accountable teams.',
    singular: 'Department', name: 'name', fields: ['name', 'description'], query: adminApi.departments,
    create: adminApi.createDepartment, update: adminApi.updateDepartment, permission: 'employee:read',
  },
  positions: {
    title: 'Positions', description: 'Maintain the position catalogue used by employees.',
    singular: 'Position', name: 'title', fields: ['title', 'description'], query: adminApi.positions,
    create: adminApi.createPosition, update: adminApi.updatePosition, permission: 'employee:read',
  },
}

function messageFor(error) {
  return getErrorMessage(error).replace('Request failed with status code 409', 'This record conflicts with an existing record.')
}

function Editor({ config, item, onClose }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState({ [config.name]: item?.[config.name] || '', description: item?.description || '' })
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      const payload = { ...values, [config.name]: values[config.name].trim(), description: values.description.trim() || null }
      if (!payload[config.name]) throw new Error(`${config.singular} name is required.`)
      return item ? config.update(item.id, payload) : config.create(payload)
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['admin', config.title] }); onClose() },
    onError: (nextError) => setError(messageFor(nextError)),
  })
  return <Modal open title={`${item ? 'Edit' : 'Create'} ${config.singular}`} onClose={onClose}>
    <form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
      <label className="full-span">{config.singular} {config.name === 'title' ? 'title' : 'name'}<input autoFocus value={values[config.name]} onChange={(e) => setValues({ ...values, [config.name]: e.target.value })} maxLength={100} /></label>
      <label className="full-span">Description<textarea value={values.description} onChange={(e) => setValues({ ...values, description: e.target.value })} maxLength={500} rows="4" /></label>
      {error && <div className="form-error full-span">{error}</div>}
      <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{item ? 'Save changes' : 'Create'}</Button></div>
    </form>
  </Modal>
}

function OrganizationPage({ kind }) {
  const config = configs[kind]
  const [search, setSearch] = useState('')
  const [editor, setEditor] = useState(null)
  const { data = [], isLoading, error, refetch } = useQuery({ queryKey: ['admin', config.title], queryFn: config.query })
  const filtered = data.filter((item) => `${item[config.name]} ${item.description || ''}`.toLowerCase().includes(search.toLowerCase()))
  return <>
    <PageHeader eyebrow="ORGANIZATION & ACCESS MANAGEMENT" title={config.title} description={config.description} action={<Button onClick={() => setEditor({})}><Plus size={17} />Create {config.singular}</Button>} />
    <Card>
      <div className="toolbar"><SearchBox value={search} onChange={setSearch} placeholder={`Search ${config.title.toLowerCase()}…`} /><span className="muted">{data.length} total</span></div>
      {isLoading ? <div className="table-loading" /> : error ? <ErrorState error={error} onRetry={refetch} /> : filtered.length === 0 ? <EmptyState title={search ? 'No matches found' : `No ${config.title.toLowerCase()} yet`} description={search ? 'Try a different search term.' : `Create your first ${config.singular.toLowerCase()} to get started.`} /> :
        <div className="table-wrap"><table><thead><tr><th>{config.singular}</th><th>Description</th><th>Status</th><th>Actions</th></tr></thead><tbody>{filtered.map((item) => <tr key={item.id}><td><strong>{item[config.name]}</strong></td><td className="muted">{item.description || '—'}</td><td><span className={`status status-${item.active === false ? 'inactive' : 'active'}`}>{item.active === false ? 'Inactive' : 'Active'}</span></td><td><Button variant="ghost" onClick={() => setEditor(item)}><Edit3 size={15} />Edit</Button></td></tr>)}</tbody></table></div>}
    </Card>
    <p className="admin-note">Deletion, manager assignment, employee counts, and detail endpoints are not available in the current backend contract.</p>
    {editor && <Editor config={config} item={editor.id ? editor : null} onClose={() => setEditor(null)} />}
  </>
}

function PermissionCatalogue({ permissions }) {
  const grouped = useMemo(() => permissions.reduce((groups, permission) => ({ ...groups, [permission.resource]: [...(groups[permission.resource] || []), permission] }), {}), [permissions])
  return <div className="permission-groups">{Object.entries(grouped).map(([resource, items]) => <div className="permission-group" key={resource}><h3>{resource}</h3>{items.map((permission) => <div className="permission-row" key={permission.id}><span><strong>{permission.action}</strong><small>{permission.description || permission.code}</small></span><code>{permission.code}</code></div>)}</div>)}</div>
}

function RolesPage() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [editor, setEditor] = useState(null)
  const [selectedRole, setSelectedRole] = useState(null)
  const { data: roles = [], isLoading, error, refetch } = useQuery({ queryKey: ['admin', 'Roles'], queryFn: adminApi.roles })
  const { data: permissions = [] } = useQuery({ queryKey: ['admin', 'Permissions'], queryFn: adminApi.permissions })
  const { data: users = [] } = useQuery({ queryKey: ['admin', 'Users'], queryFn: adminApi.users })
  const filtered = roles.filter((role) => `${role.name} ${role.description || ''}`.toLowerCase().includes(search.toLowerCase()))
  const updateRole = useMutation({ mutationFn: ({ id, payload }) => adminApi.updateRole(id, payload), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['admin', 'Roles'] }); setSelectedRole(null) } })
  const updateUser = useMutation({ mutationFn: ({ id, roleIds }) => adminApi.updateUser(id, { role_ids: roleIds }), onSuccess: () => queryClient.invalidateQueries({ queryKey: ['admin', 'Users'] }) })
  return <>
    <PageHeader eyebrow="ORGANIZATION & ACCESS MANAGEMENT" title="Roles" description="Define reusable access profiles for the workspace." action={<Button onClick={() => setEditor({})}><Plus size={17} />Create Role</Button>} />
    <Card><div className="toolbar"><SearchBox value={search} onChange={setSearch} placeholder="Search roles…" /><span className="muted">{roles.length} total</span></div>
      {isLoading ? <div className="table-loading" /> : error ? <ErrorState error={error} onRetry={refetch} /> : filtered.length === 0 ? <EmptyState title="No roles found" description="Create a role to begin configuring access." /> :
        <div className="table-wrap"><table><thead><tr><th>Role</th><th>Description</th><th>Permissions</th><th>Users</th><th>Actions</th></tr></thead><tbody>{filtered.map((role) => <tr key={role.id}><td><strong>{role.name}</strong>{role.is_system && <span className="system-label">System</span>}</td><td className="muted">{role.description || '—'}</td><td>{role.permissions.length}</td><td>{users.filter((user) => user.roles.some((userRole) => userRole.id === role.id)).length}</td><td><Button variant="ghost" onClick={() => setSelectedRole(role)}><KeyRound size={15} />Manage access</Button>{!role.is_system && <Button variant="ghost" onClick={() => setEditor(role)}><Edit3 size={15} />Edit</Button>}</td></tr>)}</tbody></table></div>}</Card>
    <p className="admin-note">System roles cannot be renamed. Role deletion is not registered by the backend.</p>
    {editor && <RoleEditor role={editor.id ? editor : null} onClose={() => setEditor(null)} />}
    {selectedRole && <RoleAccess role={selectedRole} permissions={permissions} users={users} updateRole={updateRole} updateUser={updateUser} onClose={() => setSelectedRole(null)} />}
  </>
}

function RoleEditor({ role, onClose }) {
  const queryClient = useQueryClient()
  const [name, setName] = useState(role?.name || '')
  const [description, setDescription] = useState(role?.description || '')
  const [error, setError] = useState('')
  const mutation = useMutation({ mutationFn: () => { if (!name.trim()) throw new Error('Role name is required.'); return role ? adminApi.updateRole(role.id, { name: name.trim(), description: description.trim() || null, permission_ids: role.permissions.map((item) => item.id) }) : adminApi.createRole({ name: name.trim(), description: description.trim() || null, permission_ids: [] }) }, onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['admin', 'Roles'] }); onClose() }, onError: (nextError) => setError(messageFor(nextError)) })
  return <Modal open title={`${role ? 'Edit' : 'Create'} role`} onClose={onClose}><form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}><label className="full-span">Role name<input autoFocus value={name} onChange={(e) => setName(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ''))} placeholder="e.g. manager" /></label><label className="full-span">Description<textarea value={description} onChange={(e) => setDescription(e.target.value)} rows="3" /></label>{error && <div className="form-error full-span">{error}</div>}<div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{role ? 'Save changes' : 'Create role'}</Button></div></form></Modal>
}

function RoleAccess({ role, permissions, users, updateRole, updateUser, onClose }) {
  const [selected, setSelected] = useState(new Set(role.permissions.map((item) => item.id)))
  const [error, setError] = useState('')
  const toggle = (id) => setSelected((current) => {
    const next = new Set(current)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    return next
  })
  const save = () => { setError(''); updateRole.mutate({ id: role.id, payload: { permission_ids: [...selected] } }, { onError: (nextError) => setError(messageFor(nextError)) }) }
  const setUserRole = (user, checked) => {
    const currentRoleIds = user.roles.map((userRole) => userRole.id)
    const roleIds = checked ? [...new Set([...currentRoleIds, role.id])] : currentRoleIds.filter((id) => id !== role.id)
    updateUser.mutate({ id: user.id, roleIds })
  }
  return <Modal open title={`Manage access: ${role.name}`} onClose={onClose}><div className="access-panel"><p className="muted">Select permissions from the live backend catalogue.</p><div className="permission-groups">{Object.entries(permissions.reduce((groups, permission) => ({ ...groups, [permission.resource]: [...(groups[permission.resource] || []), permission] }), {})).map(([resource, items]) => <div className="permission-group" key={resource}><h3>{resource}</h3>{items.map((permission) => <label className="permission-check" key={permission.id}><input type="checkbox" checked={selected.has(permission.id)} onChange={() => toggle(permission.id)} /><span><strong>{permission.action}</strong><small>{permission.description || permission.code}</small></span></label>)}</div>)}</div><div className="assigned-users"><h3><Users size={16} />Assign users</h3>{users.length ? users.map((user) => <label className="permission-check" key={user.id}><input type="checkbox" checked={user.roles.some((userRole) => userRole.id === role.id)} disabled={updateUser.isPending} onChange={(event) => setUserRole(user, event.target.checked)} /><span><strong>{user.username}</strong><small>{user.active ? 'Active user' : 'Inactive user'}</small></span></label>) : <span className="muted">No users available.</span>}</div>{error && <div className="form-error">{error}</div>}<div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={updateRole.isPending} onClick={save}>Save permissions</Button></div></div></Modal>
}

export default function AdminManagementPage({ kind }) {
  const user = useAuthStore((state) => state.user)
  if (!user?.is_superuser) return <Card><EmptyState title="Administrator access required" description="This area is restricted to superusers." /></Card>
  if (kind === 'roles') return <RolesPage />
  if (kind === 'permissions') return <><PageHeader eyebrow="ORGANIZATION & ACCESS MANAGEMENT" title="Permissions" description="Review the permission catalogue available for role configuration." /><Card><PermissionCatalogueLoader /></Card></>
  return <OrganizationPage kind={kind} />
}

function PermissionCatalogueLoader() {
  const { data = [], isLoading, error, refetch } = useQuery({ queryKey: ['admin', 'Permissions'], queryFn: adminApi.permissions })
  if (isLoading) return <div className="table-loading" />
  if (error) return <ErrorState error={error} onRetry={refetch} />
  if (!data.length) return <EmptyState title="No permissions available" description="The backend returned an empty permission catalogue." />
  return <PermissionCatalogue permissions={data} />
}
