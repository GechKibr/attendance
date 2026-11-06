import { ChevronDown, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { EmptyState, Status } from './PagePrimitives'
import { initials } from './pageUtils'

export default function EmployeesPage({ employees, query, setQuery, onAdd, onEdit, onDeactivate }) {
  return <section className="page"><div className="page-heading"><div><p className="eyebrow">WORKFORCE</p><h1>Employees</h1><p className="muted">Manage your team and their face enrollment.</p></div><button className="button primary" onClick={onAdd}><Plus size={17} /> Add employee</button></div>
    <div className="toolbar"><div className="search"><Search size={17} /><input placeholder="Search employees..." value={query} onChange={(event) => setQuery(event.target.value)} /></div><button className="filter-button">All employees <ChevronDown size={15} /></button></div>
    <div className="card table-card"><table><thead><tr><th>EMPLOYEE</th><th>DEPARTMENT</th><th>EMAIL</th><th>STATUS</th><th /></tr></thead><tbody>{employees.map((employee) => <tr key={employee.id}><td><div className="employee-cell"><div className="table-avatar">{initials(employee.full_name)}</div><div><strong>{employee.full_name}</strong><small>{employee.employee_code}</small></div></div></td><td>{employee.department}</td><td className="muted">{employee.email}</td><td><Status tone={employee.active ? 'active' : 'inactive'}>{employee.active ? 'Active' : 'Inactive'}</Status></td><td><div className="row-actions"><button title="Edit employee" onClick={() => onEdit(employee)}><Pencil size={16} /></button>{employee.active && <button title="Deactivate employee" onClick={() => onDeactivate(employee)}><Trash2 size={16} /></button>}</div></td></tr>)}</tbody></table>{!employees.length && <EmptyState text="No employees match your search." />}</div>
  </section>
}
