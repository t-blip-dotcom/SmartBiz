import { useEffect, useState } from 'react'
import { getList, money } from '../api'
import { Field } from '../ui.jsx'

// Choose an existing client (search by name/phone) or register a new one.
export function ClientPicker({ value, onChange }) {
  const [mode, setMode] = useState('existing')
  const [q, setQ] = useState('')
  const [found, setFound] = useState([])
  const [picked, setPicked] = useState(null)
  const [nc, setNc] = useState({ full_name: '', phone: '', email: '' })
  useEffect(() => {
    if (mode !== 'existing' || q.length < 2) { setFound([]); return }
    const t = setTimeout(() => getList('/api/clients/', { search: q, page_size: 8 }).then(setFound).catch(() => {}), 250)
    return () => clearTimeout(t)
  }, [q, mode])
  const sw = (m) => { setMode(m); onChange(m === 'new' ? { new_client: nc } : picked ? { client: picked.id } : {}) }
  return (
    <div className="mb-3">
      <div className="btn-group btn-group-sm mb-2">
        <button type="button" className={`btn ${mode === 'existing' ? 'btn-dark' : 'btn-outline-dark'}`} onClick={() => sw('existing')}>Existing client</button>
        <button type="button" className={`btn ${mode === 'new' ? 'btn-dark' : 'btn-outline-dark'}`} onClick={() => sw('new')}>New client</button>
      </div>
      {mode === 'existing' ? (<>
        {picked ? <div className="alert alert-light border py-2 d-flex justify-content-between">{picked.full_name} · {picked.phone}
          <button type="button" className="btn-close" onClick={() => { setPicked(null); onChange({}) }} /></div> : (<>
          <input className="form-control" placeholder="Search by name or phone…" value={q} onChange={(e) => setQ(e.target.value)} />
          <div className="list-group mt-1">{found.map((c) => (
            <button type="button" key={c.id} className="list-group-item list-group-item-action py-1" onClick={() => { setPicked(c); onChange({ client: c.id }) }}>{c.full_name} <span className="text-muted small">{c.phone}</span></button>))}
            {q.length >= 2 && !found.length && <div className="small text-muted p-2">No match. Use “New client”.</div>}</div></>)}
      </>) : (
        <div className="row g-2">
          {[['full_name', 'Full name'], ['phone', 'Phone (07…)'], ['email', 'Email (optional)']].map(([k, ph]) => (
            <div className="col-sm-4" key={k}><input className="form-control" placeholder={ph} value={nc[k]} onChange={(e) => { const n = { ...nc, [k]: e.target.value }; setNc(n); onChange({ new_client: n }) }} /></div>))}
        </div>)}
    </div>)
}

// Checkbox list of active services. Shows total and booking fee.
export function ServicePicker({ services, value, onChange, multiple }) {
  const toggle = (id) => onChange(value.includes(id) ? value.filter((x) => x !== id) : multiple ? [...value, id] : [id])
  return (<div className="mb-3" style={{ maxHeight: 220, overflowY: 'auto' }}>
    {services.filter((s) => s.is_active).map((s) => (
      <label key={s.id} className="d-flex justify-content-between border rounded px-2 py-1 mb-1 clickable">
        <span><input type={multiple ? 'checkbox' : 'radio'} className="form-check-input me-2" checked={value.includes(s.id)} onChange={() => toggle(s.id)} />{s.name} <span className="text-muted small">{s.duration_minutes} min</span></span>
        <span>{money(s.price)}{Number(s.booking_fee) > 0 && <span className="text-muted small"> (fee {money(s.booking_fee)})</span>}</span></label>))}
  </div>)
}

export const totals = (services, ids) => {
  const ch = services.filter((s) => ids.includes(s.id))
  const total = ch.reduce((a, s) => a + Number(s.price), 0)
  return { total, fee: Math.min(ch.reduce((a, s) => a + Number(s.booking_fee), 0), total) }
}

export const EmployeeSelect = ({ employees, value, onChange, anyLabel = 'Anyone available' }) => (
  <Field label="Employee"><select className="form-select" value={value} onChange={(e) => onChange(e.target.value)}>
    <option value="">{anyLabel}</option>{employees.filter((e) => e.is_active).map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></Field>)
