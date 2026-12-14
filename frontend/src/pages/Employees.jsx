import { useState } from 'react'
import { api } from '../api'
import { Empty, Field, Load, Modal, PageHeader, useAction, useLoad } from '../ui.jsx'
import { useAuth } from '../auth.jsx'

function Form({ emp, perms, onClose, onDone }) {
  const [f, setF] = useState(emp || { name: '', phone: '', email: '', password: '', role: 'employee', permissions: [] })
  const [run, busy, error] = useAction()
  const set = (k, v) => setF({ ...f, [k]: v })
  const login = !!emp?.has_login, isOwner = emp?.role === 'owner'
  const toggle = (p) => set('permissions', f.permissions.includes(p) ? f.permissions.filter((x) => x !== p) : [...f.permissions, p])
  const save = () => run(async () => { emp ? await api.patch(`/api/employees/${emp.id}/`, f) : await api.post('/api/employees/', f); onDone() })
  return (<Modal title={emp ? `Edit ${emp.name}` : 'Add employee'} size="modal-lg" onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button><button className="btn btn-brand" disabled={busy || !f.name} onClick={save}>Save</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <div className="row"><div className="col-md-6"><Field label="Name"><input className="form-control" value={f.name} onChange={(e) => set('name', e.target.value)} /></Field></div>
      <div className="col-md-6"><Field label="Phone"><input className="form-control" value={f.phone} onChange={(e) => set('phone', e.target.value)} /></Field></div></div>
    {!emp && <div className="border rounded p-2 mb-3"><div className="small fw-semibold mb-1">Login (optional). Give one so this person can log in and see their appointments.</div>
      <div className="row g-2"><div className="col-md-6"><input className="form-control" type="email" placeholder="Email" value={f.email} onChange={(e) => set('email', e.target.value)} /></div>
        <div className="col-md-6"><input className="form-control" type="password" placeholder="Temporary password (8+ characters)" value={f.password} onChange={(e) => set('password', e.target.value)} /></div></div></div>}
    {emp && login && !isOwner && <Field label="Reset password (optional)"><input className="form-control" type="password" onChange={(e) => set('password', e.target.value)} placeholder="Leave empty to keep the current password" /></Field>}
    {(login || !emp) && !isOwner && <>
      <Field label="Role"><select className="form-select" value={f.role} onChange={(e) => set('role', e.target.value)}><option value="employee">Employee / attendant</option><option value="manager">Manager</option></select></Field>
      <div className="fw-semibold small mb-1">What can this person do?</div>
      <div className="small text-muted mb-2">Every employee can log in, see appointments assigned to them, check clients in, and mark services in progress or completed. Tick anything extra:</div>
      {Object.entries(perms).map(([k, label]) => <label key={k} className="form-check d-block"><input type="checkbox" className="form-check-input" checked={f.permissions.includes(k)} onChange={() => toggle(k)} /> <span className="form-check-label">{label}</span></label>)}
      {f.role === 'manager' && !emp && <div className="small text-muted mt-2">Tip: managers start with every permission except settings and staff management.</div>}</>}
  </Modal>)
}

export default function Employees() {
  const { me } = useAuth()
  const s = useLoad(async () => (await api.get('/api/employees/')).data, [])
  const [modal, setModal] = useState(null); const [run, , err] = useAction()
  return (<>
    <PageHeader title="Employees" sub="Your team and what each person is allowed to do"><button className="btn btn-brand btn-sm" onClick={() => setModal({})}>+ Add employee</button></PageHeader>
    {err && <div className="alert alert-danger py-2">{err}</div>}
    <Load s={s}>{s.data && (s.data.length === 0 ? <Empty title="No employees yet" /> :
      <div className="cardx p-0 table-responsive"><table className="table mb-0"><thead><tr><th>Name</th><th>Phone</th><th>Login</th><th>Role</th><th>Extra permissions</th><th /></tr></thead>
        <tbody>{s.data.map((e) => <tr key={e.id} className={e.is_active ? '' : 'text-muted'}><td>{e.name}{!e.is_active && ' (inactive)'}</td><td>{e.phone}</td><td>{e.has_login ? e.email : 'No login'}</td><td className="text-capitalize">{e.has_login ? e.role : 'Employee'}</td>
          <td className="small">{e.role === 'owner' ? 'Everything' : e.permissions.length ? e.permissions.map((p) => me.all_permissions[p]?.split(' ').slice(0, 3).join(' ')).join(', ') : '—'}</td>
          <td className="text-end text-nowrap"><button className="btn btn-sm btn-outline-dark me-1" onClick={() => setModal({ e })}>Edit</button>
            {e.role !== 'owner' && <button className="btn btn-sm btn-outline-secondary" onClick={() => run(async () => { await api.patch(`/api/employees/${e.id}/`, { is_active: !e.is_active }); s.reload() })}>{e.is_active ? 'Deactivate' : 'Reactivate'}</button>}</td></tr>)}</tbody></table></div>)}</Load>
    {modal && <Form emp={modal.e} perms={me.all_permissions} onClose={() => setModal(null)} onDone={() => { setModal(null); s.reload() }} />}
  </>)
}
