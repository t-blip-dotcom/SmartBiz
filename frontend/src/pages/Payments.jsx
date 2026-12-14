import { useState } from 'react'
import { useAuth } from '../auth.jsx'
import { api, fmtDate, fmtDateTime, fmtTime, getList, money } from '../api'
import { Empty, Field, Load, Modal, PageHeader, StatCard, StatusBadge, useAction, useConfirm, useLoad } from '../ui.jsx'
import { PayModal } from './Appointments.jsx'

function Statement({ clientId, settings, onClose, onDone }) {
  const { can } = useAuth()
  const s = useLoad(() => api.get(`/api/debts/clients/${clientId}/statement/`).then((r) => r.data), [clientId])
  const [f, setF] = useState({ amount: '', method: 'cash', reference: '' })
  const [run, busy, error] = useAction()
  const d = s.data
  return (<Modal title={d ? `Statement · ${d.client.name}` : 'Statement'} size="modal-lg" onClose={onClose}>
    <Load s={s}>{d && (<>
      <div className="d-flex justify-content-between align-items-center mb-2"><div className="text-muted">{d.client.phone}</div><div className="fw-bold fs-5 text-danger">Owes {money(d.outstanding)}</div></div>
      {can('record_payments') && d.outstanding > 0 && <div className="border rounded p-2 mb-3"><div className="fw-semibold small mb-1">Record a repayment (applied to the oldest unpaid service first)</div>
        {error && <div className="alert alert-danger py-1 small">{error}</div>}
        <div className="row g-2"><div className="col-4"><input type="number" className="form-control" placeholder="Amount" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} /></div>
          <div className="col-3"><select className="form-select" value={f.method} onChange={(e) => setF({ ...f, method: e.target.value })}>{settings.payment_methods.map((m) => <option key={m}>{m}</option>)}</select></div>
          <div className="col-3"><input className="form-control" placeholder="M-Pesa code" value={f.reference} onChange={(e) => setF({ ...f, reference: e.target.value })} /></div>
          <div className="col-2"><button className="btn btn-brand w-100" disabled={busy || !f.amount} onClick={() => run(async () => { await api.post('/api/debts/repay/', { client: clientId, ...f }); setF({ amount: '', method: 'cash', reference: '' }); s.reload(); onDone() })}>Save</button></div></div></div>}
      <div className="table-responsive"><table className="table table-sm"><thead><tr><th>Date</th><th>Services</th><th>Status</th><th className="text-end">Price</th><th className="text-end">Paid</th><th className="text-end">Balance</th></tr></thead>
        <tbody>{d.appointments.map((a) => <tr key={a.id}><td>{fmtDate(a.date)}</td><td>{a.services}</td><td><StatusBadge status={a.status} /></td><td className="text-end">{money(a.price)}</td><td className="text-end">{money(a.paid)}</td>
          <td className={`text-end ${a.status === 'completed' && Number(a.balance) > 0 ? 'text-danger fw-semibold' : ''}`}>{money(a.balance)}</td></tr>)}</tbody></table></div>
      <h6>Payments</h6><div className="table-responsive"><table className="table table-sm"><tbody>{d.payments.map((p) => <tr key={p.id}><td>{fmtDateTime(p.paid_at)}</td><td>{p.kind_label}</td><td>{p.method} {p.reference}</td><td><StatusBadge status={p.status} label={p.status_label} /></td><td className="text-end">{p.kind === 'refund' ? '−' : ''}{money(p.amount)}</td></tr>)}</tbody></table></div></>)}</Load>
  </Modal>)
}

function Debts({ settings }) {
  const { can } = useAuth()
  const s = useLoad(async () => ({ debts: (await api.get('/api/debts/')).data, flagged: await getList('/api/appointments/', { payment_flagged: 1 }) }), [])
  const [open, setOpen] = useState(null); const [pay, setPay] = useState(null)
  const d = s.data
  return (<Load s={s}>{d && (<>
    <div className="row g-3 mb-3"><div className="col-6"><StatCard label="Total outstanding" value={d.debts.total_outstanding} tone="text-danger" /></div>
      <div className="col-6"><StatCard label={`Overdue (over ${settings.debt_due_days} days)`} value={d.debts.total_overdue} tone="text-danger" /></div></div>
    {d.flagged.length > 0 && <div className="alert alert-warning"><div className="fw-semibold mb-1">Payment due, flagged by staff</div>
      {d.flagged.map((a) => <div key={a.id} className="d-flex justify-content-between align-items-center py-1"><span>{a.client_name} · {a.services.map((x) => x.service_name).join(', ')} · owes {money(a.balance)}</span>
        {can('record_payments') && <button className="btn btn-sm btn-brand" onClick={() => setPay(a)}>Record payment</button>}</div>)}</div>}
    {d.debts.clients.length === 0 ? <Empty title="No outstanding debts" hint="Every completed service has been paid in full." /> :
      <div className="cardx p-0 table-responsive"><table className="table table-hover mb-0"><thead><tr><th>Client</th><th>Phone</th><th className="text-end">Unpaid services</th><th>Oldest unpaid</th><th className="text-end">Overdue</th><th className="text-end">Owes</th></tr></thead>
        <tbody>{d.debts.clients.map((c) => <tr key={c.client} className="clickable" onClick={() => setOpen(c.client)}><td>{c.name}</td><td>{c.phone}</td><td className="text-end">{c.services}</td><td>{fmtDate(c.oldest)}</td>
          <td className="text-end">{Number(c.overdue) > 0 ? <span className="text-danger">{money(c.overdue)}</span> : '—'}</td><td className="text-end fw-semibold">{money(c.outstanding)}</td></tr>)}</tbody></table></div>}
    {open && <Statement clientId={open} settings={settings} onClose={() => setOpen(null)} onDone={s.reload} />}
    {pay && <PayModal appt={pay} settings={settings} onClose={() => setPay(null)} onDone={() => { setPay(null); s.reload() }} />}
  </>)}</Load>)
}

function PaymentsTab({ settings, pendingOnly, onChanged }) {
  const { can } = useAuth()
  const [f, setF] = useState({ method: '', status: pendingOnly ? 'pending' : '', kind: '', search: '', from: '', to: '' })
  const s = useLoad(() => getList('/api/payments/', Object.fromEntries(Object.entries(f).filter(([, v]) => v))), [JSON.stringify(f)])
  const [verify, setVerify] = useState(null); const [amt, setAmt] = useState('')
  const [run, busy, error] = useAction(); const confirm = useConfirm()
  const reject = async (p) => { if (await confirm(`Reject the ${money(p.amount)} payment from ${p.client_name}? The booking stays unconfirmed.`, 'Reject payment')) run(async () => { await api.post(`/api/payments/${p.id}/reject/`, {}); s.reload(); onChanged() }) }
  return (<>
    {!pendingOnly && <div className="row g-2 mb-3">
      <div className="col-6 col-md-2"><select className="form-select form-select-sm" value={f.method} onChange={(e) => setF({ ...f, method: e.target.value })}><option value="">All methods</option>{settings.payment_methods.map((m) => <option key={m}>{m}</option>)}</select></div>
      <div className="col-6 col-md-2"><select className="form-select form-select-sm" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}><option value="">All statuses</option><option value="verified">Paid</option><option value="pending">Pending</option><option value="failed">Failed</option><option value="refunded">Refunded</option><option value="partially_refunded">Partially refunded</option></select></div>
      <div className="col-6 col-md-2"><select className="form-select form-select-sm" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}><option value="">All types</option><option value="booking_fee">Booking fee</option><option value="service_payment">Service payment</option><option value="debt_repayment">Debt repayment</option><option value="refund">Refund</option></select></div>
      <div className="col-6 col-md-2"><input className="form-control form-control-sm" placeholder="Client or code" value={f.search} onChange={(e) => setF({ ...f, search: e.target.value })} /></div>
      <div className="col-6 col-md-2"><input type="date" className="form-control form-control-sm" value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })} /></div>
      <div className="col-6 col-md-2"><input type="date" className="form-control form-control-sm" value={f.to} onChange={(e) => setF({ ...f, to: e.target.value })} /></div></div>}
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <Load s={s}>{s.data && (s.data.length === 0 ? <Empty title={pendingOnly ? 'No payments waiting for verification' : 'No payments match'} /> :
      <div className="cardx p-0 table-responsive"><table className="table mb-0 table-sm"><thead><tr><th>Date</th><th>Client</th><th>Type</th><th>Method / code</th><th>Status</th><th>Recorded by</th><th className="text-end">Amount</th>{pendingOnly && <th />}</tr></thead>
        <tbody>{s.data.map((p) => <tr key={p.id}><td>{fmtDateTime(p.paid_at)}</td><td>{p.client_name}</td><td>{p.kind_label}</td><td>{p.method} {p.reference}</td><td><StatusBadge status={p.status} label={p.status_label} /></td><td className="small">{p.recorded_by_name}</td>
          <td className={`text-end ${p.kind === 'refund' ? 'text-danger' : ''}`}>{p.kind === 'refund' ? '−' : ''}{money(p.amount)}</td>
          {pendingOnly && <td className="text-end text-nowrap">{can('record_payments') && <><button className="btn btn-sm btn-brand me-1" onClick={() => { setVerify(p); setAmt(p.amount) }}>Verify</button><button className="btn btn-sm btn-outline-danger" onClick={() => reject(p)}>Reject</button></>}</td>}</tr>)}</tbody></table></div>)}</Load>
    {verify && <Modal title="Verify payment" onClose={() => setVerify(null)} footer={<><button className="btn btn-light" onClick={() => setVerify(null)}>Cancel</button>
      <button className="btn btn-brand" disabled={busy} onClick={() => run(async () => { await api.post(`/api/payments/${verify.id}/verify/`, { amount: amt }); setVerify(null); s.reload(); onChanged() })}>Payment received, verify</button></>}>
      <p>Check the M-Pesa message or statement for code <strong>{verify.reference || '(none)'}</strong> from <strong>{verify.client_name}</strong> before verifying.</p>
      <Field label="Amount actually received (KSh)" hint="Change this if the client paid a different amount than claimed."><input type="number" className="form-control" value={amt} onChange={(e) => setAmt(e.target.value)} /></Field></Modal>}
  </>)
}

export default function Payments() {
  const [tab, setTab] = useState('debts'); const { can } = useAuth()
  const refs = useLoad(async () => ({ settings: (await api.get('/api/business/settings/')).data, pending: (await api.get('/api/payments/', { params: { status: 'pending', page_size: 1 } })).data.count }), [])
  const reloadPending = refs.reload
  return (<>
    <PageHeader title="Payments & Debts" sub="Money received, what clients still owe, and payments waiting to be verified" />
    <ul className="nav nav-tabs mb-3">{[['debts', 'Debts'], ['verify', `To verify${refs.data?.pending ? ` (${refs.data.pending})` : ''}`], ['all', 'All payments']].map(([k, l]) => (
      <li className="nav-item" key={k}><button className={`nav-link ${tab === k ? 'active' : ''}`} onClick={() => setTab(k)}>{l}</button></li>))}</ul>
    <Load s={refs}>{refs.data && (tab === 'debts' ? <Debts settings={refs.data.settings} /> : tab === 'verify' ? <PaymentsTab key="v" settings={refs.data.settings} pendingOnly onChanged={reloadPending} /> : <PaymentsTab key="a" settings={refs.data.settings} onChanged={reloadPending} />)}</Load>
  </>)
}
