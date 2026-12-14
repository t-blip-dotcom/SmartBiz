import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, money, monthStart, todayStr } from '../api'
import { Empty, Load, PageHeader, RangePicker, StatCard, useLoad } from '../ui.jsx'
import { Chart, Donut } from './Dashboard.jsx'

const pct = (v) => (v == null ? '—' : `${v}%`)
const TREND = { increasing: ['▲ rising', 'text-success'], declining: ['▼ declining', 'text-danger'], new: ['new', 'text-muted'], flat: ['—', 'text-muted'] }

export default function Insights() {
  const t = todayStr(); const [r, setR] = useState({ from: monthStart(t), to: t })
  const s = useLoad(() => api.get('/api/insights/', { params: r }).then((x) => x.data), [r.from, r.to])
  const d = s.data
  const delta = (cur, prev) => (prev ? `${cur >= prev ? '+' : ''}${(((cur - prev) / prev) * 100).toFixed(0)}% vs previous` : 'no previous data')
  return (<>
    <PageHeader title="Business Insights" sub={d ? `${d.period.label} compared with ${d.previous_period.label}` : ''}><RangePicker from={r.from} to={r.to} onChange={(from, to) => setR({ from, to })} /></PageHeader>
    <Load s={s}>{d && (<>
      <h6>What stands out</h6>
      {d.insights.length === 0 ? <Empty title="Nothing notable yet" /> : d.insights.map((i, k) => <div key={k} className={`insight ${i.level}`}>{i.text}</div>)}
      <div className="row g-3 my-1">
        <div className="col-6 col-lg-3"><StatCard label="Revenue" value={d.summary.revenue} hint={delta(d.summary.revenue, d.previous_summary.revenue)} /></div>
        <div className="col-6 col-lg-3"><StatCard label="Expenses" value={d.summary.expenses} hint={delta(d.summary.expenses, d.previous_summary.expenses)} /></div>
        <div className="col-6 col-lg-3"><StatCard label="Estimated profit" value={d.summary.profit} tone={d.summary.profit < 0 ? 'text-danger' : ''} hint={`Previous: ${money(d.previous_summary.profit)}`} /></div>
        <div className="col-6 col-lg-3"><StatCard label="Completed services" value={d.summary.completed} plain hint={`Previous: ${d.previous_summary.completed}`} /></div></div>
        <div className="row g-3 mb-3">
        <div className="col-lg-6"><Chart title="Revenue by service"><ResponsiveContainer><BarChart data={d.services.filter((x) => x.revenue > 0)} layout="vertical" margin={{ left: 40 }}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" fontSize={11} /><YAxis type="category" dataKey="name" fontSize={11} width={110} /><Tooltip formatter={(v) => money(v)} /><Bar dataKey="revenue" name="Revenue" fill="#0f766e" /></BarChart></ResponsiveContainer></Chart></div>
        <div className="col-lg-6"><Chart title="Expenses by category"><Donut data={d.expenses_by_category} /></Chart></div>
        <div className="col-12"><Chart title="Monthly profitability (last 6 months)"><ResponsiveContainer><BarChart data={d.monthly}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="month" fontSize={11} /><YAxis fontSize={11} tickFormatter={(v) => v / 1000 + 'k'} /><Tooltip formatter={(v) => money(v)} /><Legend />
          <Bar dataKey="revenue" name="Revenue" fill="#0f766e" /><Bar dataKey="expenses" name="Expenses" fill="#d97706" /><Bar dataKey="profit" name="Profit" fill="#16a34a" /></BarChart></ResponsiveContainer></Chart></div></div>
      <h6>Service performance</h6>
      <div className="cardx p-0 table-responsive mb-3"><table className="table table-sm mb-0"><thead><tr><th>Service</th><th className="text-end">Booked</th><th className="text-end">Completed</th><th className="text-end">Completion</th><th className="text-end">Cancelled</th><th className="text-end">No-show</th><th className="text-end">Revenue</th><th className="text-end">Avg / service</th><th>Demand</th></tr></thead>
        <tbody>{d.services.length === 0 ? <tr><td colSpan={9}><Empty title="No service activity in this period" /></td></tr> : d.services.map((x) => <tr key={x.service_id}><td>{x.name}</td><td className="text-end">{x.bookings}</td><td className="text-end">{x.completed}</td><td className="text-end">{pct(x.completion_rate)}</td>
          <td className="text-end">{x.cancelled} <span className="text-muted small">({pct(x.cancellation_rate)})</span></td><td className="text-end">{x.no_show} <span className="text-muted small">({pct(x.no_show_rate)})</span></td><td className="text-end">{money(x.revenue)}</td><td className="text-end">{money(x.avg_revenue)}</td><td className={TREND[x.trend][1]}>{TREND[x.trend][0]}</td></tr>)}</tbody></table></div>
      <p className="small text-muted">“Booked”, cancelled and no-show use the appointment date. Completed and revenue use the completion date. A service with many bookings but a low completion rate is losing money to cancellations.</p>
      <h6>Employee performance</h6>
      {d.employees.length === 0 ? <Empty title="No completed services assigned to employees" /> : <div className="cardx p-0 table-responsive"><table className="table table-sm mb-0"><thead><tr><th>Employee</th><th className="text-end">Completed</th><th className="text-end">Revenue</th><th className="text-end">Avg / service</th><th className="text-end">No-shows</th></tr></thead>
        <tbody>{d.employees.map((e) => <tr key={e.employee_id}><td>{e.name}</td><td className="text-end">{e.completed}</td><td className="text-end">{money(e.revenue)}</td><td className="text-end">{money(e.avg_revenue)}</td><td className="text-end">{e.no_shows}</td></tr>)}</tbody></table></div>}
    </>)}</Load>
  </>)
}
