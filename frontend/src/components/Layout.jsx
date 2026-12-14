import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth.jsx'

const NAV = [
  ['/dashboard', 'Dashboard', '▦', ['view_finances']],
  ['/appointments', 'Appointments', '📅', null],
  ['/clients', 'Clients', '👥', ['manage_clients', 'manage_bookings', 'register_walkins', 'record_payments']],
  ['/services', 'Services', '✂', ['manage_services']],
  ['/payments', 'Payments & Debts', '💳', ['view_finances', 'record_payments']],
  ['/expenses', 'Expenses', '🧾', ['manage_expenses', 'view_finances']],
  ['/insights', 'Business Insights', '💡', ['view_insights']],
  ['/reports', 'Reports', '📄', ['view_reports']],
  ['/employees', 'Employees', '🧑‍🤝‍🧑', ['manage_staff']],
  ['/settings', 'Settings', '⚙', ['manage_settings']],
]

export default function Layout() {
  const { me, logout, can } = useAuth()
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const link = `${window.location.origin}/book/${me.business.slug}`
  return (
    <div className="d-flex">
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="brand">SmartBiz</div>
        <nav className="nav flex-column" onClick={() => setOpen(false)}>
          {NAV.filter(([, , , p]) => !p || can(...p)).map(([to, label, icon]) => (
            <NavLink key={to} to={to} className="nav-link"><span aria-hidden>{icon}</span>{label}</NavLink>))}
        </nav>
      </aside>
      <div className="main">
        <div className="topbar d-flex justify-content-between align-items-center">
          <div className="d-flex align-items-center gap-2">
            <button className="btn btn-sm btn-outline-secondary d-lg-none" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>
            <strong>{me.business.name}</strong>
          </div>
          <div className="d-flex align-items-center gap-2">
            {can('manage_settings') && <button className="btn btn-sm btn-outline-secondary d-none d-md-inline" onClick={() => navigator.clipboard?.writeText(link)} title={link}>Copy booking link</button>}
            <span className="small text-muted d-none d-sm-inline">{me.user.full_name} · {me.role}</span>
            <button className="btn btn-sm btn-outline-dark" onClick={() => { logout(); nav('/login') }}>Log out</button>
          </div>
        </div>
        <div className="page"><Outlet /></div>
      </div>
    </div>
  )
}
