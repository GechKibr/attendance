import { AlertCircle, CheckCircle2, Loader2, Search, X } from 'lucide-react'

export function Button({ children, variant = 'primary', loading = false, className = '', ...props }) {
  return <button className={`btn btn-${variant} ${className}`} disabled={loading || props.disabled} {...props}>
    {loading && <Loader2 size={16} className="spin" />}{children}
  </button>
}

export function Card({ children, className = '' }) {
  return <section className={`card ${className}`}>{children}</section>
}

export function PageHeader({ eyebrow, title, description, action }) {
  return <div className="page-header">
    <div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1>{description && <p className="muted">{description}</p>}</div>
    {action}
  </div>
}

export function StatCard({ label, value, note, icon: Icon, tone = 'blue' }) {
  return <Card className="stat-card"><div className={`stat-icon ${tone}`}>{Icon && <Icon size={19} />}</div><div><span className="muted">{label}</span><strong>{value}</strong>{note && <small>{note}</small>}</div></Card>
}

export function StatusBadge({ value }) {
  const tone = String(value || '').toLowerCase().replaceAll('_', '-')
  return <span className={`status status-${tone}`}>{String(value || 'unknown').replaceAll('_', ' ')}</span>
}

export function EmptyState({ title = 'Nothing here yet', description = 'New activity will appear here.' }) {
  return <div className="empty"><CheckCircle2 size={28} /><strong>{title}</strong><span>{description}</span></div>
}

function fmtErrorDetail(detail) {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => {
      const field = [...(item.loc || [])].reverse().find((p) => typeof p === 'string' && p !== 'body')
      const message = String(item.msg || 'is invalid').replace(/^Value error, /, '')
      return field ? `${field}: ${message}` : message
    }).join(' · ')
  }
  if (typeof detail === 'object') return detail.message || JSON.stringify(detail)
  return String(detail)
}

export function ErrorState({ error, onRetry }) {
  const detail = error?.response?.data?.detail
  const msg = detail
    ? fmtErrorDetail(detail)
    : error?.response?.data?.message || error?.message || 'Unable to load this data.'
  return <div className="error-state">
    <AlertCircle size={20} />
    <span>{msg}</span>
    {onRetry && <Button variant="ghost" onClick={onRetry}>Retry</Button>}
  </div>
}

export function SearchBox({ value, onChange, placeholder = 'Search…' }) {
  return <label className="search-box"><Search size={17} /><input value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} /></label>
}

export function Modal({ open, title, onClose, children }) {
  if (!open) return null
  return <div className="modal-backdrop" onMouseDown={onClose}><div className="modal" onMouseDown={(e) => e.stopPropagation()}><div className="modal-title"><h2>{title}</h2><button className="icon-btn" onClick={onClose}><X size={18} /></button></div>{children}</div></div>
}
