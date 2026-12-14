import { useState } from 'react'
import { api, getList, money } from '../api'
import { Empty, Field, Load, Modal, PageHeader, useAction, useLoad } from '../ui.jsx'

const blank = { name: '', description: '', category: '', price: '', duration_minutes: 60, is_active: true, fee_required: false, fee_type: 'fixed', fee_value: '', employees: [] }

function Form({ svc, cats, emps, onClose, onDone }) {
  const [f, setF] = useState(svc ? { ...svc, category: svc.category || '' } : blank)
  const [run, busy, error] = useAction()
  const set = (k, v) => setF({ ...f, [k]: v })
  const save = () => run(async () => {
    const body = { ...f, category: f.category || null, fee_value: f.fee_required ? f.fee_value : 0 }
    svc ? await api.patch(`/api/services/${svc.id}/`, body) : await api.post('/api/services/', body); onDone()
  })
  return (<Modal title={svc ? 'Edit service' : 'New service'} size="modal-lg" onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button><button className="btn btn-brand" disabled={busy || !f.name || !f.price} onClick={save}>Save</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    {svc && <div className="alert alert-light border small py-2">Price changes apply to new bookings only. Completed and booked appointments keep the price they had.</div>}
    <div className="row"><div className="col-md-6"><Field label="Service name"><input className="form-control" value={f.name} onChange={(e) => set('name', e.target.value)} /></Field></div>
      <div className="col-md-6"><Field label="Category"><select className="form-select" value={f.category} onChange={(e) => set('category', e.target.value)}><option value="">None</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field></div></div>
    <Field label="Description"><input className="form-control" value={f.description} onChange={(e) => set('description', e.target.value)} /></Field>
    <div className="row"><div className="col-6"><Field label="Price (KSh)"><input type="number" min="0" className="form-control" value={f.price} onChange={(e) => set('price', e.target.value)} /></Field></div>
      <div className="col-6"><Field label="Duration (minutes)"><input type="number" min="5" step="5" className="form-control" value={f.duration_minutes} onChange={(e) => set('duration_minutes', e.target.value)} /></Field></div></div>
    <div className="border rounded p-2 mb-3"><label className="form-check"><input type="checkbox" className="form-check-input" checked={f.fee_required} onChange={(e) => set('fee_required', e.target.checked)} /> <span className="form-check-label">Require a booking fee (it counts towards the price)</span></label>
      {f.fee_required && <div className="row g-2 mt-1"><div className="col-6"><select className="form-select" value={f.fee_type} onChange={(e) => set('fee_type', e.target.value)}><option value="fixed">Fixed amount (KSh)</option><option value="percent">Percentage of price</option></select></div>
        <div className="col-6"><input type="number" min="0" className="form-control" placeholder={f.fee_type === 'fixed' ? 'e.g. 300' : 'e.g. 20'} value={f.fee_value} onChange={(e) => set('fee_value', e.target.value)} /></div></div>}</div>
    <Field label="Employees who can do this service" hint="Leave all unticked to allow any employee.">
      <div className="d-flex flex-wrap gap-3">{emps.map((e) => <label key={e.id} className="form-check"><input type="checkbox" className="form-check-input" checked={f.employees.includes(e.id)} onChange={() => set('employees', f.employees.includes(e.id) ? f.employees.filter((x) => x !== e.id) : [...f.employees, e.id])} /> <span className="form-check-label">{e.name}</span></label>)}</div></Field>
    <label className="form-check"><input type="checkbox" className="form-check-input" checked={f.is_active} onChange={(e) => set('is_active', e.target.checked)} /> <span className="form-check-label">Available for booking</span></label>
  </Modal>)
}

export default function Services() {
  const [modal, setModal] = useState(null); const [cat, setCat] = useState('')
  const s = useLoad(async () => ({ services: await getList('/api/services/'), cats: await getList('/api/service-categories/'), emps: (await api.get('/api/employees/', { params: { active: 1 } })).data }), [])
  const [run, , err] = useAction()
  const addCat = () => run(async () => { await api.post('/api/service-categories/', { name: cat }); setCat(''); s.reload() })
  return (<>
    <PageHeader title="Services" sub="What you offer, prices and booking fees"><button className="btn btn-brand btn-sm" onClick={() => setModal({})}>+ New service</button></PageHeader>
    <div className="d-flex gap-2 mb-3"><input className="form-control form-control-sm" style={{ maxWidth: 220 }} placeholder="New category name" value={cat} onChange={(e) => setCat(e.target.value)} /><button className="btn btn-sm btn-outline-dark" disabled={!cat} onClick={addCat}>Add category</button></div>
    {err && <div className="alert alert-danger py-2">{err}</div>}
    <Load s={s}>{s.data && (s.data.services.length === 0 ? <Empty title="No services yet" hint="Add your first service so clients can book it." /> :
      <div className="cardx p-0 table-responsive"><table className="table mb-0"><thead><tr><th>Service</th><th>Category</th><th className="text-end">Price</th><th className="text-end">Duration</th><th className="text-end">Booking fee</th><th>Status</th><th /></tr></thead>
        <tbody>{s.data.services.map((v) => <tr key={v.id} className={v.is_active ? '' : 'text-muted'}><td>{v.name}</td><td>{v.category_name}</td><td className="text-end">{money(v.price)}</td><td className="text-end">{v.duration_minutes} min</td>
          <td className="text-end">{v.fee_required ? money(v.booking_fee) : '—'}</td><td>{v.is_active ? 'Available' : 'Hidden'}</td><td className="text-end"><button className="btn btn-sm btn-outline-dark" onClick={() => setModal({ v })}>Edit</button></td></tr>)}</tbody></table></div>)}</Load>
    {modal && s.data && <Form svc={modal.v} cats={s.data.cats} emps={s.data.emps} onClose={() => setModal(null)} onDone={() => { setModal(null); s.reload() }} />}
  </>)
}
