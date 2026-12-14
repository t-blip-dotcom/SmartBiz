import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, addDays, mondayOf, money, monthStart, todayStr } from '../api'
import { Empty, Load, PageHeader, RangePicker, StatCard, useLoad } from '../ui.jsx'

const COLORS = ['#0f766e', '#d97706', '#2563eb', '#9333ea', '#dc2626', '#65a30d', '#0891b2', '#be185d']
const tip = (v) => money(v)

export const Chart = ({ title, children, h = 260 }) => (
  <div className="cardx h-100"><div className="fw-semibold mb-2">{title}</div><div style={{ height: h }}>{children}</div></div>)

export const Donut = ({ data }) => data?.length ? (
  <ResponsiveContainer><PieChart><Pie data={data} dataKey="value" nameKey="name" innerRadius={50} outerRadius={85} paddingAngle={2}>
    {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip formatter={tip} /><Legend /></PieChart></ResponsiveContainer>
) : <Empty title="No data for this period" />

export default function Dashboard() {
  const t = todayStr()
  const [r, setR] = useState({ from: monthStart(t), to: t })
  const s = useLoad(() => api.get('/api/dashboard/', { params: r }).then((x) => x.data), [r.from, r.to])
  const presets = [['Today', t, t], ['This week', mondayOf(t), t], ['This month', monthStart(t), t], ['Last 30 days', addDays(t, -29), t]]
  const d = s.data
  return (<>
    <PageHeader title="Dashboard" sub={d ? `Period: ${d.period.label}` : ''}>
      <div className="btn-group btn-group-sm">{presets.map(([l, a, b]) => (
        <button key={l} className={`btn ${r.from === a && r.to === b ? 'btn-dark' : 'btn-outline-dark'}`} onClick={() => setR({ from: a, to: b })}>{l}</button>))}</div>
      <RangePicker from={r.from} to={r.to} onChange={(from, to) => setR({ from, to })} />
    </PageHeader>
    <Load s={s}>{d && (<>
      <div className="row g-3 mb-3">
        <div className="col-6 col-lg-3"><StatCard label="Revenue earned" value={d.summary.revenue} hint="Completed services" /></div>
        <div className="col-6 col-lg-3"><StatCard label="Payments collected" value={d.summary.collected} hint="Cash actually received (net of refunds)" /></div>
        <div className="col-6 col-lg-3"><StatCard label="Outstanding debts" value={d.summary.outstanding} tone="text-danger" hint="Unpaid balances, as of today" /></div>
        <div className="col-6 col-lg-3"><StatCard label="Recorded expenses" value={d.summary.expenses} hint="Confirmed expenses only" /></div>
        <div className="col-6 col-lg-3"><StatCard label="Estimated operating profit" value={d.summary.profit} tone={d.summary.profit < 0 ? 'text-danger' : 'text-success'} hint="Estimate: revenue − recorded expenses" /></div>
        <div className="col-6 col-lg-3"><StatCard label="Appointments" value={d.summary.total} plain hint={`${d.summary.completed} completed`} /></div>
        <div className="col-6 col-lg-3"><StatCard label="Cancelled / No-shows" value={`${d.summary.cancelled} / ${d.summary.no_show}`} hint="Counted separately" /></div>
        <div className="col-6 col-lg-3"><StatCard label="Booking fees kept" value={d.summary.kept_booking_fees} hint="From cancelled / no-show bookings; not in revenue" /></div>
      </div>
      <div className="row g-3">
        <div className="col-lg-8"><Chart title="Revenue, expenses and profit">
          <ResponsiveContainer><LineChart data={d.series}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="label" fontSize={11} /><YAxis fontSize={11} tickFormatter={(v) => (v / 1000) + 'k'} /><Tooltip formatter={tip} /><Legend />
            <Line dataKey="revenue" name="Revenue" stroke="#0f766e" strokeWidth={2} dot={false} /><Line dataKey="collected" name="Collected" stroke="#2563eb" strokeDasharray="4 3" dot={false} />
            <Line dataKey="expenses" name="Expenses" stroke="#d97706" strokeWidth={2} dot={false} /><Line dataKey="profit" name="Profit" stroke="#16a34a" strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer></Chart></div>
        <div className="col-lg-4"><Chart title="Revenue by service"><Donut data={d.revenue_by_service} /></Chart></div>
        <div className="col-lg-4"><Chart title="Expenses by category"><Donut data={d.expenses_by_category} /></Chart></div>
        <div className="col-lg-4"><Chart title="Payment methods (money received)"><Donut data={d.payment_methods} /></Chart></div>
        <div className="col-lg-4"><Chart title="Appointment trends">
          <ResponsiveContainer><BarChart data={d.series}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="label" fontSize={11} /><YAxis allowDecimals={false} fontSize={11} /><Tooltip /><Legend />
            <Bar dataKey="completed" name="Completed" stackId="a" fill="#0f766e" /><Bar dataKey="cancelled" name="Cancelled" stackId="a" fill="#d97706" /><Bar dataKey="no_show" name="No-show" stackId="a" fill="#dc2626" /></BarChart></ResponsiveContainer></Chart></div>
      </div>
      <p className="text-muted small mt-3">Revenue earned counts services completed in the period. Collected counts money received. Booking fees and debt repayments are payments, never extra revenue, so nothing is counted twice. Profit is an estimate because only recorded expenses are included.</p>
    </>)}</Load>
  </>)
}
