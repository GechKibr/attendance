import { AlertCircle, CheckCircle2, Loader2, Search, X } from 'lucide-react'

/* ── Button ──────────────────────────────────────────────── */
export function Button({ children, variant = 'primary', loading = false, className = '', ...props }) {
  return (
    <button
      className={`btn btn-${variant} ${className}`}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading && <Loader2 size={15} className="spin" />}
      {children}
    </button>
  )
}

/* ── Card ────────────────────────────────────────────────── */
export function Card({ children, className = '' }) {
  return <section className={`card ${className}`}>{children}</section>
}

/* ── Page header ─────────────────────────────────────────── */
export function PageHeader({ eyebrow, title, description, action }) {
  return (
    <div className="page-header">
      <div className="page-header-left">
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p className="desc">{description}</p>}
      </div>
      {action && <div style={{ flexShrink: 0 }}>{action}</div>}
    </div>
  )
}

/* ── Stat card ───────────────────────────────────────────── */
export function StatCard({ label, value, note, icon: Icon, tone = 'blue' }) {
  return (
    <Card className="stat-card">
      <div className={`stat-icon ${tone}`}>
        {Icon && <Icon size={20} />}
      </div>
      <div className="stat-card-body">
        <span className="stat-label">{label}</span>
        <strong>{value}</strong>
        {note && <small>{note}</small>}
      </div>
    </Card>
  )
}

/* ── Status badge ────────────────────────────────────────── */
export function StatusBadge({ value }) {
  const raw = String(value || 'unknown')
  /* normalise: underscores and spaces → hyphens, lower-case */
  const tone = raw.toLowerCase().replace(/[\s_]/g, '-')
  /* humanise: underscores and hyphens → spaces */
  const label = raw.replace(/[_-]/g, ' ')
  return <span className={`status status-${tone}`}>{label}</span>
}

/* ── Empty state ─────────────────────────────────────────── */
export function EmptyState({
  title = 'Nothing here yet',
  description = 'New activity will appear here.',
  large = false,
}) {
  return (
    <div className={`empty${large ? ' large' : ''}`}>
      <CheckCircle2 size={30} />
      <strong>{title}</strong>
      <span>{description}</span>
    </div>
  )
}

/* ── Error detail formatter ──────────────────────────────── */
function fmtErrorDetail(detail) {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const field = [...(item.loc || [])].reverse().find(
          (p) => typeof p === 'string' && p !== 'body',
        )
        const message = String(item.msg || 'is invalid').replace(/^Value error, /, '')
        return field ? `${field}: ${message}` : message
      })
      .join(' · ')
  }
  if (typeof detail === 'object') return detail.message || JSON.stringify(detail)
  return String(detail)
}

/* ── Error state ─────────────────────────────────────────── */
export function ErrorState({ error, onRetry }) {
  const detail = error?.response?.data?.detail
  const msg = detail
    ? fmtErrorDetail(detail)
    : error?.response?.data?.message || error?.message || 'Unable to load this data.'
  return (
    <div className="error-state">
      <AlertCircle size={20} />
      <span style={{ flex: 1 }}>{msg}</span>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry} style={{ flexShrink: 0 }}>
          Retry
        </Button>
      )}
    </div>
  )
}

/* ── Search box ──────────────────────────────────────────── */
export function SearchBox({ value, onChange, placeholder = 'Search…' }) {
  return (
    <label className="search-box">
      <Search size={16} />
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
      />
    </label>
  )
}

/* ── Modal ───────────────────────────────────────────────── */
export function Modal({ open, title, onClose, children, wide = false }) {
  if (!open) return null
  return (
    <div
      className="modal-backdrop"
      onMouseDown={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div
        className="modal"
        style={wide ? { width: 'min(760px, 100%)' } : undefined}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="modal-title">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close dialog">
            <X size={18} />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}
