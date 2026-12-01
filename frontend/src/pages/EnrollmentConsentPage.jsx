import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, ShieldOff } from 'lucide-react'
import { adminApi, getErrorMessage, workflowApi } from '../api/client'
import { Button, Card, EmptyState, ErrorState, Modal, PageHeader, SearchBox, StatusBadge } from '../components/ui'
import { useAuthStore } from '../store/authStore'

const DEFAULT_POLICY_VERSION = 'face-enrollment-v1'
const DEFAULT_DOCUMENT_REF = 'biometric-consent-policy'
const CONSENT_TYPES = ['biometric_face', 'punch_snapshot']
const POLICY_MAX_LENGTH = 20

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : '—'
}

function validate(values) {
  if (!values.employee_id) return 'Select an employee.'
  if (!values.consent_type) return 'Select a consent type.'
  const pv = values.policy_version.trim()
  if (!pv) return 'Policy version is required.'
  if (pv.length > POLICY_MAX_LENGTH) return `Policy version must be ${POLICY_MAX_LENGTH} characters or fewer.`
  return ''
}

// ── Record consent modal ──────────────────────────────────────────────────────
function ConsentForm({ employees, onClose }) {
  const queryClient = useQueryClient()
  const [values, setValues] = useState({
    employee_id: '',
    consent_type: 'biometric_face',
    policy_version: DEFAULT_POLICY_VERSION,
    document_ref: DEFAULT_DOCUMENT_REF,
  })
  const [error, setError] = useState('')
  const set = (key, val) => setValues((current) => ({ ...current, [key]: val }))

  const mutation = useMutation({
    mutationFn: () => {
      const problem = validate(values)
      if (problem) throw new Error(problem)
      return workflowApi.recordConsent({
        employee_id: Number(values.employee_id),
        consent_type: values.consent_type,
        policy_version: values.policy_version.trim(),
        document_ref: values.document_ref.trim() || null,
      })
    },
    onSuccess: (result) => {
      // Invalidate the per-employee consent query so the row updates
      queryClient.invalidateQueries({ queryKey: ['enrollment', 'consent', result.employee_id] })
      onClose()
    },
    onError: (err) => setError(getErrorMessage(err)),
  })

  return (
    <Modal open title="Record consent" onClose={onClose}>
      <form
        className="form-grid"
        onSubmit={(event) => { event.preventDefault(); setError(''); mutation.mutate() }}
      >
        <label className="full-span">
          Employee
          <select required value={values.employee_id} onChange={(e) => set('employee_id', e.target.value)}>
            <option value="">Select employee</option>
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>{emp.full_name} · {emp.employee_code}</option>
            ))}
          </select>
        </label>
        <label>
          Consent type
          <select required value={values.consent_type} onChange={(e) => set('consent_type', e.target.value)}>
            {CONSENT_TYPES.map((ct) => (
              <option key={ct} value={ct}>{ct.replaceAll('_', ' ')}</option>
            ))}
          </select>
        </label>
        <label>
          Policy version
          <input
            required
            maxLength={POLICY_MAX_LENGTH}
            value={values.policy_version}
            onChange={(e) => set('policy_version', e.target.value)}
            placeholder={`Max ${POLICY_MAX_LENGTH} characters`}
          />
        </label>
        <label className="full-span">
          Document reference
          <input
            maxLength={500}
            value={values.document_ref}
            onChange={(e) => set('document_ref', e.target.value)}
            placeholder="Optional — link or identifier for the consent document"
          />
        </label>
        {error && <div className="form-error full-span">{error}</div>}
        <div className="modal-actions">
          <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
          <Button loading={mutation.isPending}>Record consent</Button>
        </div>
      </form>
    </Modal>
  )
}

// ── Withdraw consent modal ────────────────────────────────────────────────────
// The backend route is POST /enrollment/consents/{employee_id}/withdraw
function WithdrawModal({ employee, onClose }) {
  const queryClient = useQueryClient()
  const [error, setError] = useState('')

  const mutation = useMutation({
    mutationFn: () => workflowApi.withdrawConsent(employee.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['enrollment', 'consent', employee.id] })
      onClose()
    },
    onError: (err) => setError(getErrorMessage(err)),
  })

  return (
    <Modal open title="Withdraw consent" onClose={!mutation.isPending ? onClose : undefined}>
      <div className="confirm-content">
        <p>
          Withdraw all biometric consent for <strong>{employee.full_name}</strong>? This deletes
          their stored face templates and they will no longer be recognized at kiosks.
        </p>
        {error && <div className="form-error">{error}</div>}
        <div className="modal-actions">
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>Cancel</Button>
          <Button variant="danger" loading={mutation.isPending} onClick={() => mutation.mutate()}>
            <ShieldOff size={15} />
            Withdraw consent
          </Button>
        </div>
      </div>
    </Modal>
  )
}

// ── Per-employee consent row ──────────────────────────────────────────────────
// Fetches the latest consent for this employee via their enrollment sessions list.
// The sessions response includes consent info on the session object.
function EmployeeConsentRow({ employee, onWithdraw }) {
  const { data: sessions = [], isLoading } = useQuery({
    queryKey: ['enrollment', 'consent', employee.id],
    queryFn: () => workflowApi.enrollmentSessions({ employee_id: employee.id }),
    staleTime: 60000,
  })

  // Derive consent state from sessions: if any session was approved it means
  // consent was recorded; if no active session exists the state is unknown.
  const latestSession = sessions[0]
  const hasActiveEnrollment = sessions.some((s) => s.status === 'approved')
  const consentStatus = isLoading
    ? 'loading'
    : hasActiveEnrollment
      ? 'active'
      : sessions.length > 0
        ? 'pending'
        : 'none'

  return (
    <tr>
      <td>
        <strong>{employee.full_name}</strong>
        <span className="table-subtext">{employee.employee_code}</span>
      </td>
      <td>{employee.department?.name || '—'}</td>
      <td>
        {isLoading
          ? <span className="muted">…</span>
          : <StatusBadge value={consentStatus} />}
      </td>
      <td>{latestSession ? formatDate(latestSession.created_at) : '—'}</td>
      <td>{latestSession ? <StatusBadge value={latestSession.status} /> : '—'}</td>
      <td>
        <div className="table-actions">
          <Button
            variant="ghost"
            style={{ color: 'var(--red)' }}
            onClick={() => onWithdraw(employee)}
            disabled={isLoading}
          >
            <ShieldOff size={15} />
            Withdraw
          </Button>
        </div>
      </td>
    </tr>
  )
}

// ── Page ──────────────────────────────────────────────────────────────────────
export default function EnrollmentConsentPage() {
  const user = useAuthStore((state) => state.user)
  const [search, setSearch] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [withdrawing, setWithdrawing] = useState(null)

  const { data: employees = [], isLoading, error, refetch } = useQuery({
    queryKey: ['admin', 'Employees'],
    queryFn: () => adminApi.employees({ include_inactive: false }),
    enabled: Boolean(user?.is_superuser),
  })

  const filtered = useMemo(() => {
    const q = search.toLowerCase()
    return employees.filter((e) =>
      !q || `${e.full_name} ${e.employee_code} ${e.department?.name || ''}`.toLowerCase().includes(q),
    )
  }, [employees, search])

  if (!user?.is_superuser) {
    return (
      <Card>
        <EmptyState
          title="Administrator access required"
          description="Enrollment consent management is restricted to superusers."
        />
      </Card>
    )
  }

  return (
    <>
      <PageHeader
        eyebrow="ENROLLMENT"
        title="Consent Management"
        description="Record and withdraw employee biometric consent for face recognition."
        action={
          <Button onClick={() => setShowForm(true)}>
            <Plus size={17} />
            Record consent
          </Button>
        }
      />
      <Card>
        <div className="toolbar">
          <SearchBox value={search} onChange={setSearch} placeholder="Search by name, code, or department…" />
          <span className="muted">{filtered.length} employee{filtered.length !== 1 ? 's' : ''}</span>
        </div>

        {isLoading ? (
          <div className="table-loading large" />
        ) : error ? (
          <ErrorState error={error} onRetry={refetch} />
        ) : filtered.length === 0 ? (
          <EmptyState title="No employees found" description="Try adjusting the search." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Department</th>
                  <th>Consent status</th>
                  <th>Last session</th>
                  <th>Session status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((employee) => (
                  <EmployeeConsentRow
                    key={employee.id}
                    employee={employee}
                    onWithdraw={setWithdrawing}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {showForm && (
        <ConsentForm employees={employees} onClose={() => setShowForm(false)} />
      )}
      {withdrawing && (
        <WithdrawModal employee={withdrawing} onClose={() => setWithdrawing(null)} />
      )}
    </>
  )
}
