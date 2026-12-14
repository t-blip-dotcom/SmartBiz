import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth.jsx'
import { ConfirmProvider, Spinner } from './ui.jsx'
import Layout from './components/Layout.jsx'
import { Login, Register } from './pages/Auth.jsx'
import PublicBooking from './pages/PublicBooking.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Appointments from './pages/Appointments.jsx'
import Clients from './pages/Clients.jsx'
import Services from './pages/Services.jsx'
import Payments from './pages/Payments.jsx'
import Expenses from './pages/Expenses.jsx'
import Insights from './pages/Insights.jsx'
import Reports from './pages/Reports.jsx'
import Employees from './pages/Employees.jsx'
import Settings from './pages/Settings.jsx'

function Guard({ perm, children }) {
  const { can } = useAuth()
  if (perm && !can(...perm)) return <div className="alert alert-warning">You do not have permission to open this page. Ask the business owner to grant access.</div>
  return children
}

export default function App() {
  const { me, loading, can } = useAuth()
  if (loading) return <Spinner text="Starting SmartBiz…" />
  return (
    <ConfirmProvider>
      <Routes>
        <Route path="/book/:slug" element={<PublicBooking />} />
        <Route path="/login" element={me ? <Navigate to="/" /> : <Login />} />
        <Route path="/register" element={me ? <Navigate to="/" /> : <Register />} />
        <Route element={me ? <Layout /> : <Navigate to="/login" />}>
          <Route index element={<Navigate to={can('view_finances') ? '/dashboard' : '/appointments'} replace />} />
          <Route path="dashboard" element={<Guard perm={['view_finances']}><Dashboard /></Guard>} />
          <Route path="appointments" element={<Appointments />} />
          <Route path="clients" element={<Guard perm={['manage_clients', 'manage_bookings', 'register_walkins', 'record_payments']}><Clients /></Guard>} />
          <Route path="services" element={<Guard perm={['manage_services']}><Services /></Guard>} />
          <Route path="payments" element={<Guard perm={['view_finances', 'record_payments']}><Payments /></Guard>} />
          <Route path="expenses" element={<Guard perm={['manage_expenses', 'view_finances']}><Expenses /></Guard>} />
          <Route path="insights" element={<Guard perm={['view_insights']}><Insights /></Guard>} />
          <Route path="reports" element={<Guard perm={['view_reports']}><Reports /></Guard>} />
          <Route path="employees" element={<Guard perm={['manage_staff']}><Employees /></Guard>} />
          <Route path="settings" element={<Guard perm={['manage_settings']}><Settings /></Guard>} />
        </Route>
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </ConfirmProvider>
  )
}
