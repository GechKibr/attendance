import { useEffect, useState } from 'react'
import { Pencil, Plus, Shield, Trash2 } from 'lucide-react'
import api from '../api'

const emptyRole = { name: '', description: '', permission_ids: [] }

export default function AccessControlPage({ onNotify, onError }) {
  const [roles, setRoles] = useState([])
  const [permissions, setPermissions] = useState([])
  const [roleForm, setRoleForm] = useState(emptyRole)
  const [editingRole, setEditingRole] = useState(null)
  const [permissionForm, setPermissionForm] = useState({ resource: '', action: '', description: '' })
  const [loading, setLoading] = useState(true)

  const load = async () => {
    try {
      const [{ data: nextRoles }, { data: nextPermissions }] = await Promise.all([
        api.get('/api/admin/access-control/roles'),
        api.get('/api/admin/access-control/permissions'),
      ])
      setRoles(nextRoles)
      setPermissions(nextPermissions)
    } catch (error) {
      onError(error)
    } finally {
      setLoading(false)
    }
  }

  // oxlint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load() }, [])

  const saveRole = async (event) => {
    event.preventDefault()
    try {
      if (editingRole) {
        await api.put(`/api/admin/access-control/roles/${editingRole.id}`, roleForm)
        onNotify('Role updated.')
      } else {
        await api.post('/api/admin/access-control/roles', roleForm)
        onNotify('Role created.')
      }
      setRoleForm(emptyRole)
      setEditingRole(null)
      await load()
    } catch (error) {
      onError(error)
    }
  }

  const removeRole = async (role) => {
    if (!window.confirm(`Delete the ${role.name} role?`)) return
    try {
      await api.delete(`/api/admin/access-control/roles/${role.id}`)
      onNotify('Role deleted.')
      await load()
    } catch (error) {
      onError(error)
    }
  }

  const createPermission = async (event) => {
    event.preventDefault()
    try {
      await api.post('/api/admin/access-control/permissions', permissionForm)
      setPermissionForm({ resource: '', action: '', description: '' })
      onNotify('Permission created.')
      await load()
    } catch (error) {
      onError(error)
    }
  }

  const removePermission = async (permission) => {
    if (!window.confirm(`Delete ${permission.name}?`)) return
    try {
      await api.delete(`/api/admin/access-control/permissions/${permission.id}`)
      onNotify('Permission deleted.')
      await load()
    } catch (error) {
      onError(error)
    }
  }

  const togglePermission = (permissionId) => {
    const selected = roleForm.permission_ids.includes(permissionId)
    setRoleForm({
      ...roleForm,
      permission_ids: selected
        ? roleForm.permission_ids.filter((id) => id !== permissionId)
        : [...roleForm.permission_ids, permissionId],
    })
  }

  if (loading) return <div className="loading">Loading access control...</div>

  return <div className="access-control">
    <div className="page-heading">
      <div><p className="eyebrow">ADMINISTRATION</p><h1>Roles & permissions</h1><p className="muted">Control which parts of Attendly each role can access.</p></div>
      <Shield size={28} />
    </div>
    <div className="access-grid">
      <section className="card access-panel">
        <div className="panel-heading"><div><h2>{editingRole ? 'Edit role' : 'Create role'}</h2><p className="muted">Assign permissions to a role.</p></div></div>
        <form onSubmit={saveRole} className="stack-form">
          <label className="field">Name<input value={roleForm.name} onChange={(event) => setRoleForm({ ...roleForm, name: event.target.value })} required minLength="2" /></label>
          <label className="field">Description<textarea value={roleForm.description} onChange={(event) => setRoleForm({ ...roleForm, description: event.target.value })} rows="2" /></label>
          <div className="permission-picker"><strong>Permissions</strong>{permissions.map((permission) => <label key={permission.id} className="check-row"><input type="checkbox" checked={roleForm.permission_ids.includes(permission.id)} onChange={() => togglePermission(permission.id)} /><span><b>{permission.name}</b><small>{permission.description || 'No description'}</small></span></label>)}</div>
          <div className="form-actions"><button type="submit" className="button primary">{editingRole ? 'Save changes' : 'Create role'}</button>{editingRole && <button type="button" className="button secondary" onClick={() => { setEditingRole(null); setRoleForm(emptyRole) }}>Cancel</button>}</div>
        </form>
      </section>
      <section className="card access-panel">
        <div className="panel-heading"><div><h2>Roles</h2><p className="muted">{roles.length} configured roles</p></div></div>
        <div className="access-list">{roles.map((role) => <div className="access-row" key={role.id}><div><strong>{role.name}</strong><small>{role.description || 'No description'} · {role.permissions.length} permissions</small></div><div className="row-actions"><button title="Edit role" onClick={() => { setEditingRole(role); setRoleForm({ name: role.name, description: role.description || '', permission_ids: role.permissions.map((permission) => permission.id) }) }}><Pencil size={16} /></button>{role.name !== 'admin' && <button title="Delete role" onClick={() => removeRole(role)}><Trash2 size={16} /></button>}</div></div>)}</div>
      </section>
      <section className="card access-panel">
        <div className="panel-heading"><div><h2>Permissions</h2><p className="muted">Create reusable resource actions.</p></div></div>
        <form onSubmit={createPermission} className="inline-form">
          <input placeholder="Resource" value={permissionForm.resource} onChange={(event) => setPermissionForm({ ...permissionForm, resource: event.target.value })} required />
          <input placeholder="Action" value={permissionForm.action} onChange={(event) => setPermissionForm({ ...permissionForm, action: event.target.value })} required />
          <input placeholder="Description" value={permissionForm.description} onChange={(event) => setPermissionForm({ ...permissionForm, description: event.target.value })} />
          <button className="button primary" title="Add permission"><Plus size={16} /></button>
        </form>
        <div className="access-list">{permissions.map((permission) => <div className="access-row" key={permission.id}><div><strong>{permission.name}</strong><small>{permission.description || 'No description'}</small></div><button className="icon-button" title="Delete permission" onClick={() => removePermission(permission)}><Trash2 size={16} /></button></div>)}</div>
      </section>
    </div>
  </div>
}
