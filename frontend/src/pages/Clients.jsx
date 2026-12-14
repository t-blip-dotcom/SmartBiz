import { useState } from 'react'
import { useAuth } from '../auth.jsx'
import { api, fmtDate, getList, money } from '../api'
import { Empty, Field, Load, Modal, PageHeader, StatusBadge, useAction, useLoad } from '../ui.jsx'

function ClientForm({ client, onClose, onDone }) {
  const [f, setF] = useState(client || { full_name: '', phone: '', email: '', notes: '' })
  const [run, busy, error] = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (<Modal title={client ? 'Edit client' : 'New client'} onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button>
    <button className="btn btn-brand" disabled={busy || !f.full_name || !f.phone} onClick={() => run(async () => { client ? await api.patch(`/api/clients/${client.id}/`, f) : await api.post('/api/clients/', f); onDone() })}>Save</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <Field label="Full name"><input className="form-control" value={f.full_name} onChange={set('full_name')} /></Field>
    <Field label="Phone number"><input className="form-control" value={f.phone} onChange={set('phone')} placeholder="0712 345 678" /></Field>
    <Field label="Email (optional)"><input className="form-control" type="email" value={f.email} onChange={set('email')} /></Field>
    <Field label="Notes" className="mb-0"><textarea className="form-control" rows={2} value={f.notes} onChange={set('notes')} /></Field>
  </Modal>)
}

function Detail({ client, onClose, onEdit }) {
  const { can } = useAuth()
  const fin = can('view_finances', 'record_payments')
  const s = useLoad(() => fin ? api.get(`/api/debts/clients/${client.id}/statement/`).then((r) => r.data)
    : getList('/api/appointments/', { client: client.id }).then((l) => ({ appointments: l.map((a) => ({ id: a.id, date: a.starts_at, status: a.status, services: a.services.map((x) => x.service_name).join(', '), price: a.total_price, paid: a.paid, balance: a.balance })), payments: [] })), [client.id])
  return (<Modal title={client.full_name} size="modal-lg" onClose={onClose} footer={<button className="btn btn-outline-dark" onClick={onEdit}>Edit details</button>}>
    <div className="mb-2 text-muted">{client.phone} {client.email && `· ${client.email}`}</div>
    <div className="row g-2 mb-3">{[['Visits', client.visits], ['Total spent', money(client.total_spent)], ['Owes', money(client.outstanding)], ['Cancellations / no-shows', `${client.cancellations} / ${client.no_shows}`]].map(([l, v]) => (
      <div className="col-6 col-md-3" key={l}><div className="stat py-2"><div className="label">{l}</div><div className="fw-bold">{v}</div></div></div>))}</div>
    <h6>Account statement</h6>
    <Load s={s}>{s.data && (s.data.appointments.length === 0 ? <Empty title="No appointments yet" /> :
      <div className="table-responsive"><table className="table table-sm"><thead><tr><th>Date</th><th>Services</th><th>Status</th><th className="text-end">Price</th><th className="text-end">Paid</th><th className="text-end">Balance</th></tr></thead>
        <tbody>{s.data.appointments.map((a) => <tr key={a.id}><td>{fmtDate(a.date)}</td><td>{a.services}</td><td><StatusBadge status={a.status} /></td><td className="text-end">{money(a.price)}</td><td className="text-end">{money(a.paid)}</td>
          <td className={`text-end ${a.status === 'completed' && Number(a.balance) > 0 ? 'text-danger fw-semibold' : ''}`}>{money(a.balance)}</td></tr>)}</tbody></table></div>)}</Load>
    {fin && s.data?.payments?.length > 0 && <><h6 className="mt-3">Payment history</h6><div className="table-responsive"><table className="table table-sm"><tbody>{s.data.payments.map((p) => (
      <tr key={p.id}><td>{fmtDate(p.paid_at)}</td><td>{p.kind_label}</td><td>{p.method} {p.reference}</td><td><StatusBadge status={p.status} label={p.status_label} /></td><td className="text-end">{p.kind === 'refund' ? '−' : ''}{money(p.amount)}</td></tr>))}</tbody></table></div></>}
  </Modal>)
}

export default function Clients() {
  const [q, setQ] = useState(''); const [modal, setModal] = useState(null)
  const s = useLoad(() => getList('/api/clients/', { search: q || undefined }), [q])
  return (<>
    <PageHeader title="Clients" sub="Everyone you serve, with their history and balances"><button className="btn btn-brand btn-sm" onClick={() => setModal({ t: 'form' })}>+ New client</button></PageHeader>
    <input className="form-control mb-3" style={{ maxWidth: 360 }} placeholder="Search by name or phone…" value={q} onChange={(e) => setQ(e.target.value)} />
    <Load s={s}>{s.data && (s.data.length === 0 ? <Empty title={q ? 'No clients match your search' : 'No clients yet'} hint="Clients are also created automatically when someone books." /> :
      <div className="cardx p-0 table-responsive"><table className="table table-hover mb-0"><thead><tr><th>Name</th><th>Phone</th><th className="text-end">Visits</th><th className="text-end">Total spent</th><th className="text-end">Owes</th><th className="text-end">Cancelled / No-show</th></tr></thead>
        <tbody>{s.data.map((c) => <tr key={c.id} className="clickable" onClick={() => setModal({ t: 'detail', c })}><td>{c.full_name}</td><td>{c.phone}</td><td className="text-end">{c.visits}</td><td className="text-end">{money(c.total_spent)}</td>
          <td className={`text-end ${Number(c.outstanding) > 0 ? 'text-danger fw-semibold' : ''}`}>{money(c.outstanding)}</td><td className="text-end">{c.cancellations} / {c.no_shows}</td></tr>)}</tbody></table></div>)}</Load>
    {modal?.t === 'form' && <ClientForm client={modal.c} onClose={() => setModal(null)} onDone={() => { setModal(null); s.reload() }} />}
    {modal?.t === 'detail' && <Detail client={modal.c} onClose={() => setModal(null)} onEdit={() => setModal({ t: 'form', c: modal.c })} />}
  </>)
}
