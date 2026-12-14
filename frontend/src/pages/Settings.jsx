import { useState } from 'react'
import { api, DAYS } from '../api'
import { useAuth } from '../auth.jsx'
import { Field, Load, PageHeader, useAction, useLoad } from '../ui.jsx'

export default function Settings() {
  const { me } = useAuth()
  const s = useLoad(async () => ({ b: (await api.get('/api/business/')).data, st: (await api.get('/api/business/settings/')).data }), [])
  const [b, setB] = useState(null); const [st, setSt] = useState(null); const [logo, setLogo] = useState(null)
  const [run, busy, error] = useAction(); const [ok, setOk] = useState('')
  if (s.data && !b) { setB(s.data.b); setSt(s.data.st) }
  const link = `${window.location.origin}/book/${me.business.slug}`
  const save = () => run(async () => {
    const fd = new FormData(); ['name', 'description', 'location', 'phone', 'email'].forEach((k) => fd.append(k, b[k] ?? '')); if (logo) fd.append('logo', logo)
    await api.patch('/api/business/', fd)
    const { ...rest } = st
    await api.patch('/api/business/settings/', { ...rest, opening_time: rest.opening_time.slice(0, 5), closing_time: rest.closing_time.slice(0, 5) })
    setOk('Saved.'); setTimeout(() => setOk(''), 3000)
  })
  const num = (k) => (e) => setSt({ ...st, [k]: Number(e.target.value) })
  const toggleDay = (i) => setSt({ ...st, working_days: st.working_days.includes(i) ? st.working_days.filter((x) => x !== i) : [...st.working_days, i] })
  const toggleMethod = (m) => setSt({ ...st, payment_methods: st.payment_methods.includes(m) ? st.payment_methods.filter((x) => x !== m) : [...st.payment_methods, m] })
  const [extra, setExtra] = useState('')
  return (<>
    <PageHeader title="Settings" sub="Business profile, opening hours, booking policies and payment methods"><button className="btn btn-brand" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save changes'}</button></PageHeader>
    {error && <div className="alert alert-danger py-2">{error}</div>}{ok && <div className="alert alert-success py-2">{ok}</div>}
    <Load s={s}>{b && st && (<div className="row g-3">
      <div className="col-lg-6"><div className="cardx h-100"><h6>Business profile</h6>
        <Field label="Business name"><input className="form-control" value={b.name} onChange={(e) => setB({ ...b, name: e.target.value })} /></Field>
        <Field label="Description"><textarea className="form-control" rows={2} value={b.description} onChange={(e) => setB({ ...b, description: e.target.value })} /></Field>
        <div className="row"><div className="col-6"><Field label="Location"><input className="form-control" value={b.location} onChange={(e) => setB({ ...b, location: e.target.value })} /></Field></div>
          <div className="col-6"><Field label="Phone"><input className="form-control" value={b.phone} onChange={(e) => setB({ ...b, phone: e.target.value })} /></Field></div></div>
        <Field label="Email"><input className="form-control" value={b.email} onChange={(e) => setB({ ...b, email: e.target.value })} /></Field>
        <Field label="Logo" className="mb-0">{b.logo && <img src={b.logo} alt="" style={{ height: 48 }} className="d-block mb-1" />}<input type="file" className="form-control" accept="image/*" onChange={(e) => setLogo(e.target.files[0])} /></Field></div></div>
      <div className="col-lg-6"><div className="cardx h-100"><h6>Public booking link</h6>
        <div className="input-group mb-3"><input className="form-control" readOnly value={link} /><button className="btn btn-outline-dark" onClick={() => navigator.clipboard?.writeText(link)}>Copy</button></div>
        <h6>Opening hours</h6>
        <div className="row"><div className="col-6"><Field label="Opens"><input type="time" className="form-control" value={st.opening_time.slice(0, 5)} onChange={(e) => setSt({ ...st, opening_time: e.target.value })} /></Field></div>
          <div className="col-6"><Field label="Closes"><input type="time" className="form-control" value={st.closing_time.slice(0, 5)} onChange={(e) => setSt({ ...st, closing_time: e.target.value })} /></Field></div></div>
        <Field label="Working days"><div className="d-flex flex-wrap gap-2">{DAYS.map((d, i) => <label key={d} className="form-check"><input type="checkbox" className="form-check-input" checked={st.working_days.includes(i)} onChange={() => toggleDay(i)} /> <span className="form-check-label">{d}</span></label>)}</div></Field>
        <div className="row"><div className="col-6"><Field label="Time slot step (minutes)"><input type="number" min="5" className="form-control" value={st.slot_minutes} onChange={num('slot_minutes')} /></Field></div>
          <div className="col-6"><Field label="Minimum notice (minutes)"><input type="number" min="0" className="form-control" value={st.min_notice_minutes} onChange={num('min_notice_minutes')} /></Field></div></div>
        <label className="form-check"><input type="checkbox" className="form-check-input" checked={st.allow_multiple_services} onChange={(e) => setSt({ ...st, allow_multiple_services: e.target.checked })} /> <span className="form-check-label">Allow several services in one appointment</span></label></div></div>
      <div className="col-lg-6"><div className="cardx h-100"><h6>Booking fee and cancellation policy</h6>
        <Field label="Unpaid online slot is held for (minutes)"><input type="number" min="1" className="form-control" value={st.hold_minutes} onChange={num('hold_minutes')} /></Field>
        <Field label="Free cancellation notice (hours)"><input type="number" min="0" className="form-control" value={st.cancellation_notice_hours} onChange={num('cancellation_notice_hours')} /></Field>
        <div className="row"><div className="col-4"><Field label="Refund: on time %"><input type="number" min="0" max="100" className="form-control" value={st.early_cancel_refund_percent} onChange={num('early_cancel_refund_percent')} /></Field></div>
          <div className="col-4"><Field label="Refund: late %"><input type="number" min="0" max="100" className="form-control" value={st.late_cancel_refund_percent} onChange={num('late_cancel_refund_percent')} /></Field></div>
          <div className="col-4"><Field label="Refund: no-show %"><input type="number" min="0" max="100" className="form-control" value={st.no_show_refund_percent} onChange={num('no_show_refund_percent')} /></Field></div></div>
        <label className="form-check"><input type="checkbox" className="form-check-input" checked={st.admin_can_confirm_unpaid} onChange={(e) => setSt({ ...st, admin_can_confirm_unpaid: e.target.checked })} /> <span className="form-check-label">Authorised staff may confirm a booking before its fee is paid</span></label>
        <Field label="A debt becomes overdue after (days)" className="mt-3 mb-0"><input type="number" min="1" className="form-control" value={st.debt_due_days} onChange={num('debt_due_days')} /></Field></div></div>
      <div className="col-lg-6"><div className="cardx h-100"><h6>Payment methods</h6>
        <div className="d-flex flex-wrap gap-3 mb-2">{[...new Set(['cash', 'mpesa', 'bank', 'card', ...st.payment_methods])].map((m) => <label key={m} className="form-check"><input type="checkbox" className="form-check-input" checked={st.payment_methods.includes(m)} onChange={() => toggleMethod(m)} /> <span className="form-check-label">{m}</span></label>)}</div>
        <div className="input-group input-group-sm mb-3" style={{ maxWidth: 300 }}><input className="form-control" placeholder="Add another method" value={extra} onChange={(e) => setExtra(e.target.value.toLowerCase())} /><button className="btn btn-outline-dark" disabled={!extra} onClick={() => { toggleMethod(extra); setExtra('') }}>Add</button></div>
        <Field label="M-Pesa till / paybill shown to clients"><input className="form-control" value={st.mpesa_till} onChange={(e) => setSt({ ...st, mpesa_till: e.target.value })} placeholder="e.g. Till 123456" /></Field>
        <Field label="Payment instructions" className="mb-0"><textarea className="form-control" rows={2} value={st.payment_instructions} onChange={(e) => setSt({ ...st, payment_instructions: e.target.value })} /></Field></div></div>
    </div>)}</Load>
  </>)
}
