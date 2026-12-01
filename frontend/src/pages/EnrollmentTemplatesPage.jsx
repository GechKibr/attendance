import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { adminApi, getErrorMessage, workflowApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatusBadge } from '../components/ui'
import { useAuthStore } from '../store/authStore'

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function DeleteTemplateModal({ template, employees, onClose }) {
  const queryClient = useQueryClient()
  const [error, setError] = useState('')
  const employee = employees.find((e) => e.id === template.employee_id)
  const mutation = useMutation({
    mutationFn: () => workflowApi.deleteTemplate(template.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['enrollment', 'templates'] })
      onClose()
    },
    onError: (err) => setError(getErrorMessage(err)),
  })
  return (
    <Modal open title="Delete template" onClose={!mutation.isPending ? onClose : undefined}>
      <div className="confirm-content">
        <p>
          Permanently delete template <strong>#{template.id}</strong>
          {employee && <> for <strong>{employee.full_name}</strong></>}?
          {' '}The face vector will be removed and the employee may no longer be recognized at kiosks.
        </p>
        <p className="muted" style={{ fontSize: 12 }}>
          Created: {formatDate(template.created_at)}
          {template.quality_score != null && ` · Quality: ${template.quality_score}`}
        </p>
        {error && <div className="form-error">{error}</div>}
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>Cancel</Button>
          <Button variant="danger" loading={mutation.isPending} onClick={() => mutation.mutate()}>
            <Trash2 size={15} />
            Delete template
          </Button>
        </div>
      </div>
    </Modal>
  )
}

export default function EnrollmentTemplatesPage() {
  const user = useAuthStore((state) => state.user)
  const [search, setSearch] = useState('')
  const [employeeFilter, setEmployeeFilter] = useState('')
  const [deleting, setDeleting] = useState(null)

  const { data: employees = [] } = useQuery({
    queryKey: ['admin', 'Employees'],
    queryFn: () => adminApi.employees({ include_inactive: false }),
    enabled: Boolean(user?.is_superuser),
  })

  const { data: templates = [], isLoading, error, refetch } = useQuery({
    queryKey: ['enrollment', 'templates', employeeFilter],
    queryFn: () => workflowApi.templates(employeeFilter ? { employee_id: employeeFilter } : undefined),
    enabled: Boolean(user?.is_superuser),
  })

  const filtered = useMemo(() => {
    const q = search.toLowerCase()
    return templates.filter((t) => {
      if (!q) return true
      const emp = employees.find((e) => e.id === t.employee_id)
      return `${emp?.full_name || ''} ${emp?.employee_code || ''}`.toLowerCase().includes(q)
    })
  }, [templates, employees, search])

  if (!user?.is_superuser) {
    return (
      <Card>
        <EmptyState
          title="Administrator access required"
          description="Enrollment template management is restricted to superusers."
        />
      </Card>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="ENROLLMENT"
        title="Face Templates"
        description="Review and manage stored biometric face templates used for attendance recognition."
      />
      <Card>
        <div className="toolbar user-toolbar">
          <SearchBox value={search} onChange={setSearch} placeholder="Search by employee name or code…" />
          <select
            value={employeeFilter}
            onChange={(e) => { setEmployeeFilter(e.target.value) }}
          >
            <option value="">All employees</option>
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>{emp.full_name}</option>
            ))}
          </select>
          <span className="muted">{filtered.length} template{filtered.length !== 1 ? 's' : ''}</span>
        </div>

        {isLoading ? (
          <div className="table-loading large" />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No face templates"
            description={employeeFilter ? 'This employee has no stored templates.' : 'No enrollment templates have been created yet.'}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Template ID</th>
                  <th>Employee</th>
                  <th>Status</th>
                  <th>Quality score</th>
                  <th>Source session</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((template) => {
                  const emp = employees.find((e) => e.id === template.employee_id)
                  return (
                    <tr key={template.id}>
                      <td><span className="table-subtext">#{template.id}</span></td>
                      <td>
                        <strong>{emp?.full_name || `Employee #${template.employee_id}`}</strong>
                        <span className="table-subtext">{emp?.employee_code || '—'}</span>
                      </td>
                      <td><StatusBadge value={template.status || 'active'} /></td>
                      <td>
                        {template.quality_score != null
                          ? <span>{template.quality_score}</span>
                          : <span className="muted">—</span>}
                      </td>
                      <td>
                        {template.session_id
                          ? <span className="table-subtext">Session #{template.session_id}</span>
                          : <span className="muted">—</span>}
                      </td>
                      <td>{formatDate(template.created_at)}</td>
                      <td>
                        <Button
                          variant="ghost"
                          style={{ color: 'var(--red)' }}
                          onClick={() => setDeleting(template)}
                        >
                          <Trash2 size={15} />
                          Delete
                        </Button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {deleting && (
        <DeleteTemplateModal
          template={deleting}
          employees={employees}
          onClose={() => setDeleting(null)}
        />
      )}
    </>
  )
}
