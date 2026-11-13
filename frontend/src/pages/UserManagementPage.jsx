import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Edit3, Eye, KeyRound, Plus, ShieldCheck, UserRound } from 'lucide-react'
import { adminApi, getErrorMessage } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox } from '../components/ui'
import { useAuthStore } from '../store/authStore'

function errorMessage(error) {
  return getErrorMessage(error).replace('Request failed with status code 409', 'This username or employee link is already in use.')
}

function dateLabel(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function UserDetails({ user, employee, onClose }) {
  return <Modal open title={`User details: ${user.username}`} onClose={onClose}>
    <div className="user-details">
      <div className="detail-grid">
        <div><span className="muted">User ID</span><strong>{user.id}</strong></div>
        <div><span className="muted">Status</span><strong className={user.active ? 'text-success' : 'text-danger'}>{user.active ? 'Active' : 'Inactive'}</strong></div>
        <div><span className="muted">Linked employee</span><strong>{employee ? `${employee.full_name} (#${employee.id})` : user.employee_id ? `Employee #${user.employee_id}` : 'None'}</strong></div>
        <div><span className="muted">Account type</span><strong>{user.is_superuser ? 'Superuser' : 'Standard administrator'}</strong></div>
        <div><span className="muted">Created</span><strong>{dateLabel(user.created_at)}</strong></div>
        <div><span className="muted">Updated</span><strong>{dateLabel(user.updated_at)}</strong></div>
      </div>
      <div className="detail-section"><h3>Assigned roles</h3>{user.roles.length ? <div className="role-chips">{user.roles.map((role) => <span className="user-chip" key={role.id}><ShieldCheck size={14} />{role.name}</span>)}</div> : <span className="muted">No roles assigned.</span>}</div>
    </div>
  </Modal>
}

function PasswordReset({ user, onClose }) {
  const queryClient = useQueryClient()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [mustChange, setMustChange] = useState(true)
  const [revokeSessions, setRevokeSessions] = useState(true)
  const [error, setError] = useState('')
  const mutation = useMutation({
    mutationFn: () => {
      if (password.length < 8) throw new Error('Password must contain at least 8 characters.')
      if (password !== confirm) throw new Error('Passwords do not match.')
      return adminApi.resetUserPassword(user.id, { new_password: password, must_change_password: mustChange, revoke_sessions: revokeSessions })
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['admin', 'Users'] }); onClose() },
    onError: (nextError) => setError(errorMessage(nextError)),
  })
  return <Modal open title={`Reset password: ${user.username}`} onClose={onClose}><form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
    <p className="muted full-span">The new password is sent only to the authenticated backend and is never displayed after submission.</p>
    <label className="full-span">New password<input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
    <label className="full-span">Confirm password<input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></label>
    <label className="check-label full-span"><input type="checkbox" checked={mustChange} onChange={(e) => setMustChange(e.target.checked)} /> Require password change at next login</label>
    <label className="check-label full-span"><input type="checkbox" checked={revokeSessions} onChange={(e) => setRevokeSessions(e.target.checked)} /> Revoke active sessions</label>
    {error && <div className="form-error full-span">{error}</div>}
    <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}><KeyRound size={15} />Reset password</Button></div>
  </form></Modal>
}

function UserEditor({ user, roles, employees, onClose }) {
  const queryClient = useQueryClient()
  const isEditing = Boolean(user)
  const [username, setUsername] = useState(user?.username || '')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [employeeId, setEmployeeId] = useState(user?.employee_id ? String(user.employee_id) : '')
  const [active, setActive] = useState(user?.active ?? true)
  const [isSuperuser, setIsSuperuser] = useState(user?.is_superuser ?? false)
  const [mustChangePassword, setMustChangePassword] = useState(user?.must_change_password ?? true)
  const [roleIds, setRoleIds] = useState(user?.roles.map((role) => role.id) || [])
  const [roleSearch, setRoleSearch] = useState('')
  const [error, setError] = useState('')
  const visibleRoles = roles.filter((role) => role.name.toLowerCase().includes(roleSearch.toLowerCase()))
  const mutation = useMutation({
    mutationFn: () => {
      if (!username.trim()) throw new Error('Username is required.')
      if (!isEditing && password.length < 8) throw new Error('Password must contain at least 8 characters.')
      if (!isEditing && password !== confirm) throw new Error('Passwords do not match.')
      if (isEditing) return adminApi.updateUser(user.id, { employee_id: employeeId ? Number(employeeId) : null, active, is_superuser: isSuperuser, must_change_password: mustChangePassword, role_ids: roleIds })
      return adminApi.createUser({ username: username.trim(), password, employee_id: employeeId ? Number(employeeId) : null, active, is_superuser: isSuperuser, must_change_password: mustChangePassword, role_ids: roleIds })
    },
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['admin', 'Users'] }); onClose() },
    onError: (nextError) => setError(errorMessage(nextError)),
  })
  const toggleRole = (id) => setRoleIds((current) => current.includes(id) ? current.filter((roleId) => roleId !== id) : [...current, id])
  return <Modal open title={`${isEditing ? 'Edit' : 'Create'} user`} onClose={onClose}><form className="form-grid" onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}>
    <label className="full-span">Username<input autoFocus value={username} disabled={isEditing} onChange={(e) => setUsername(e.target.value)} maxLength={100} /></label>
    {!isEditing && <><label>Temporary password<input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label><label>Confirm password<input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} /></label></>}
    <label className="full-span">Linked employee<select value={employeeId} onChange={(e) => setEmployeeId(e.target.value)}><option value="">No linked employee</option>{employees.map((employee) => <option value={employee.id} key={employee.id}>{employee.full_name} · {employee.employee_code}</option>)}</select></label>
    <label className="check-label"><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} /> Active account</label>
    <label className="check-label"><input type="checkbox" checked={mustChangePassword} onChange={(e) => setMustChangePassword(e.target.checked)} /> Require password change</label>
    <label className="check-label full-span"><input type="checkbox" checked={isSuperuser} onChange={(e) => setIsSuperuser(e.target.checked)} /> Superuser access</label>
    <div className="role-picker full-span"><div className="role-picker-heading"><strong>Assigned roles</strong><span className="muted">{roleIds.length} selected</span></div><SearchBox value={roleSearch} onChange={setRoleSearch} placeholder="Search roles…" />{visibleRoles.length ? visibleRoles.map((role) => <label className="permission-check" key={role.id}><input type="checkbox" checked={roleIds.includes(role.id)} onChange={() => toggleRole(role.id)} /><span><strong>{role.name}</strong><small>{role.description || 'No description'}</small></span></label>) : <span className="muted">No matching roles.</span>}</div>
    {error && <div className="form-error full-span">{error}</div>}
    <div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button loading={mutation.isPending}>{isEditing ? 'Save changes' : 'Create user'}</Button></div>
  </form></Modal>
}

function ConfirmStatus({ user, onClose }) {
  const queryClient = useQueryClient()
  const mutation = useMutation({ mutationFn: () => adminApi.updateUser(user.id, { active: !user.active }), onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['admin', 'Users'] }); onClose() } })
  const action = user.active ? 'deactivate' : 'activate'
  return <Modal open title={`${action[0].toUpperCase()}${action.slice(1)} account`} onClose={onClose}><div className="confirm-content"><p>{user.active ? 'This user will no longer be able to log in until the account is activated again.' : 'This user will be able to log in again.'}</p>{mutation.error && <div className="form-error">{errorMessage(mutation.error)}</div>}<div className="modal-actions"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button variant={user.active ? 'danger' : 'primary'} loading={mutation.isPending} onClick={() => mutation.mutate()}>{action}</Button></div></div></Modal>
}

export default function UserManagementPage() {
  const user = useAuthStore((state) => state.user)
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [editor, setEditor] = useState(null)
  const [details, setDetails] = useState(null)
  const [statusUser, setStatusUser] = useState(null)
  const [passwordUser, setPasswordUser] = useState(null)
  const { data: users = [], isLoading, error, refetch } = useQuery({ queryKey: ['admin', 'Users'], queryFn: adminApi.users, enabled: Boolean(user?.is_superuser) })
  const { data: roles = [] } = useQuery({ queryKey: ['admin', 'Roles'], queryFn: adminApi.roles, enabled: Boolean(user?.is_superuser) })
  const { data: employees = [] } = useQuery({ queryKey: ['admin', 'Employees'], queryFn: () => adminApi.employees({ include_inactive: true }), enabled: Boolean(user?.is_superuser) })
  const filtered = useMemo(() => users.filter((item) => {
    const matchesSearch = item.username.toLowerCase().includes(search.toLowerCase())
    const matchesRole = !roleFilter || item.roles.some((role) => String(role.id) === roleFilter)
    const matchesStatus = statusFilter === 'all' || (statusFilter === 'active' ? item.active : !item.active)
    return matchesSearch && matchesRole && matchesStatus
  }), [users, search, roleFilter, statusFilter])
  if (!user?.is_superuser) return <Card><EmptyState title="Administrator access required" description="User management is restricted to superusers." /></Card>
  return <>
    <PageHeader eyebrow="USER MANAGEMENT" title="User Management" description="Manage system accounts, roles, and account status." action={<Button onClick={() => setEditor({})}><Plus size={17} />Create User</Button>} />
    <Card>
      <div className="toolbar user-toolbar"><SearchBox value={search} onChange={setSearch} placeholder="Search by username…" /><select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}><option value="">All roles</option>{roles.map((role) => <option value={role.id} key={role.id}>{role.name}</option>)}</select><select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}><option value="all">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select><span className="muted">{filtered.length} of {users.length}</span></div>
      {isLoading ? <div className="table-loading" /> : error ? <ErrorState error={error} onRetry={refetch} /> : filtered.length === 0 ? <EmptyState title={users.length ? 'No matching users' : 'No users found'} description={users.length ? 'Adjust the search or filters.' : 'Create the first system account to get started.'} /> : <div className="table-wrap"><table><thead><tr><th>ID</th><th>Username</th><th>Linked employee</th><th>Roles</th><th>Status</th><th>Created</th><th>Actions</th></tr></thead><tbody>{filtered.map((item) => { const employee = employees.find((candidate) => candidate.id === item.employee_id); return <tr key={item.id}><td>#{item.id}</td><td><div className="person-cell"><div className="avatar soft"><UserRound size={16} /></div><div><strong>{item.username}</strong>{item.is_superuser && <span>Superuser</span>}</div></div></td><td>{employee?.full_name || (item.employee_id ? `Employee #${item.employee_id}` : '—')}</td><td><div className="role-chips">{item.roles.length ? item.roles.map((role) => <span className="user-chip" key={role.id}>{role.name}</span>) : <span className="muted">None</span>}</div></td><td><span className={`status status-${item.active ? 'active' : 'inactive'}`}>{item.active ? 'Active' : 'Inactive'}</span></td><td>{dateLabel(item.created_at)}</td><td><div className="table-actions"><Button variant="ghost" onClick={() => setDetails(item)}><Eye size={15} />View</Button><Button variant="ghost" onClick={() => setEditor(item)}><Edit3 size={15} />Edit</Button><Button variant="ghost" onClick={() => setPasswordUser(item)}><KeyRound size={15} />Reset</Button><Button variant="ghost" onClick={() => setStatusUser(item)}>{item.active ? 'Deactivate' : 'Activate'}</Button></div></td></tr> })}</tbody></table></div>}
    </Card>
    <p className="admin-note">Email, user deletion, pagination, and a separate detail endpoint are not supported by the current backend contract. Details are shown from the loaded admin user response.</p>
    {editor && <UserEditor user={editor.id ? editor : null} roles={roles} employees={employees} onClose={() => setEditor(null)} />}
    {details && <UserDetails user={details} employee={employees.find((candidate) => candidate.id === details.employee_id)} onClose={() => setDetails(null)} />}
    {statusUser && <ConfirmStatus user={statusUser} onClose={() => setStatusUser(null)} />}
    {passwordUser && <PasswordReset user={passwordUser} onClose={() => setPasswordUser(null)} />}
  </>
}
