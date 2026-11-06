import { Users } from 'lucide-react'

export function Stat({ icon, label, value, detail }) {
  return <div className="stat card"><div className="stat-icon">{icon}</div><div><p>{label}</p><strong>{value}</strong><small>{detail}</small></div></div>
}

export function EmptyState({ text }) {
  return <div className="empty"><Users size={22} /><span>{text}</span></div>
}

export function Status({ children, tone = 'active' }) {
  return <span className={`status status-${tone}`}><span />{children}</span>
}
