import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { api, errMsg, fmtDate, fmtTime, money, addDays, todayStr, DAYS } from '../api'
import { Field, Spinner, StatusBadge, useAction, useLoad } from '../ui.jsx'

const Section = ({ n, title, children, dim }) => (
  <div className={`cardx mb-3 ${dim ? 'opacity-50' : ''}`}><div className="fw-semibold mb-2"><span className="badge bg-dark me-2">{n}</span>{title}</div>{children}</div>)

function Status({ slug, refId, info }) {
  const [, setSp] = useSearchParams()
  const [b, setB] = useState(null)
  const [err, setErr] = useState('')
  const [code, setCode] = useState('')
  const [run, busy, payErr] = useAction()
  const load = () => api.get(`/api/public/${slug}/booking/${refId}/`).then((r) => setB(r.data)).catch((e) => setErr(errMsg(e)))
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t) }, [refId])
  if (err) return <div className="alert alert-danger">{err}</div>
  if (!b) return <Spinner />
  const feeLeft = Math.max(Number(b.booking_fee_required) - Number(b.paid), 0)
  return (
    <div className="cardx">
      <div className="d-flex justify-content-between align-items-center mb-2"><h2 className="h5 mb-0">Your booking</h2><StatusBadge status={b.status} label={b.status_label} /></div>
      <div>{b.services.map((s) => s.name).join(', ')} · {fmtDate(b.starts_at)} at {fmtTime(b.starts_at)}{b.employee && <> with {b.employee}</>}</div>
      <table className="table table-sm w-auto my-3"><tbody>
        <tr><td>Total price</td><td className="text-end">{money(b.total_price)}</td></tr>
        {Number(b.booking_fee_required) > 0 && <><tr><td>Booking fee (part of the price)</td><td className="text-end">{money(b.booking_fee_required)}</td></tr>
          <tr><td>Balance to pay at the salon</td><td className="text-end fw-semibold">{money(Number(b.total_price) - Number(b.booking_fee_required))}</td></tr></>}
      </tbody></table>
      {b.status === 'confirmed' && <div className="alert alert-success mb-0"><strong>Booking confirmed.</strong> We look forward to seeing you. Please arrive a few minutes early.</div>}
      {b.status === 'pending_payment' && !b.payment_awaiting_verification && <>
        <div className="alert alert-warning">To confirm your booking, pay the booking fee of <strong>{money(feeLeft)}</strong>{info.mpesa_till && <> via M-Pesa to <strong>{info.mpesa_till}</strong></>}. {info.payment_instructions}
          {b.hold_seconds_left > 0 && <div className="small mt-1">Your time slot is held for about {Math.ceil(b.hold_seconds_left / 60)} more minute(s).</div>}</div>
        <Field label="M-Pesa confirmation code" hint="The 10-character code in the M-Pesa message, e.g. SGL1A2B3C4"><input className="form-control text-uppercase" maxLength={10} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} /></Field>
        {payErr && <div className="alert alert-danger py-2">{payErr}</div>}
        <button className="btn btn-brand" disabled={busy || code.length !== 10} onClick={() => run(async () => { await api.post(`/api/public/${slug}/booking/${refId}/pay/`, { reference: code }); load() })}>{busy ? 'Sending…' : 'I have paid'}</button></>}
      {b.status === 'pending_payment' && b.payment_awaiting_verification && <div className="alert alert-info mb-0">Thank you. We are checking your payment. This page updates automatically and your booking is confirmed once the payment is verified.</div>}
      {b.status === 'expired' && <div className="alert alert-secondary mb-0">The time slot was released because the booking fee was not received in time. <button className="btn btn-link p-0" onClick={() => setSp({})}>Book again</button></div>}
      {['cancelled', 'no_show'].includes(b.status) && <div className="alert alert-secondary mb-0">This booking is no longer active. <button className="btn btn-link p-0" onClick={() => setSp({})}>Make a new booking</button></div>}
    </div>)
}

export default function PublicBooking() {
  const { slug } = useParams()
  const [sp, setSp] = useSearchParams()
  const refId = sp.get('ref')
  const info = useLoad(() => api.get(`/api/public/${slug}/`).then((r) => r.data), [slug])
  const [ids, setIds] = useState([])
  const [emp, setEmp] = useState('')
  const [date, setDate] = useState(addDays(todayStr(), 1))
  const [slots, setSlots] = useState(null)
  const [slot, setSlot] = useState('')
  const [c, setC] = useState({ full_name: '', phone: '', email: '' })
  const [run, busy, error] = useAction()

  useEffect(() => {
    setSlot(''); setSlots(null)
    if (!ids.length) return
    api.get(`/api/public/${slug}/slots/`, { params: { date, service_ids: ids.join(','), employee_id: emp || undefined } })
      .then((r) => setSlots(r.data)).catch(() => setSlots([]))
  }, [ids, emp, date, slug])

  if (info.loading) return <Spinner />
  if (info.error) return <div className="container py-5"><div className="alert alert-danger">This booking link is not valid.</div></div>
  const b = info.data
  const chosen = b.services.filter((s) => ids.includes(s.id))
  const total = chosen.reduce((a, s) => a + Number(s.price), 0)
  const fee = Math.min(chosen.reduce((a, s) => a + Number(s.booking_fee), 0), total)
  const capable = b.employees.filter((e) => chosen.every((s) => !s.employee_ids.length || s.employee_ids.includes(e.id)))
  const toggle = (id) => setIds(ids.includes(id) ? ids.filter((x) => x !== id) : b.allow_multiple_services ? [...ids, id] : [id])
  const submit = () => run(async () => {
    const r = await api.post(`/api/public/${slug}/book/`, { ...c, service_ids: ids, employee_id: emp || null, starts_at: slot })
    setSp({ ref: r.data.ref })
  })
  const closed = !b.working_days.includes((new Date(date + 'T12:00:00').getDay() + 6) % 7)

  return (
    <div className="container py-4" style={{ maxWidth: 720 }}>
      <div className="text-center mb-4">
        {b.logo && <img src={b.logo} alt="" style={{ height: 64 }} className="mb-2" />}
        <h1 className="h3 mb-1">{b.name}</h1>
        <div className="text-muted small">{[b.location, b.phone].filter(Boolean).join(' · ')}</div>
        {b.description && <p className="mt-2">{b.description}</p>}
      </div>
      {refId ? <Status slug={slug} refId={refId} info={b} /> : (<>
        <Section n="1" title={b.allow_multiple_services ? 'Choose service(s)' : 'Choose a service'}>
          {b.services.length === 0 && <div className="text-muted">No services are available for online booking yet.</div>}
          {b.services.map((s) => (
            <label key={s.id} className="d-flex justify-content-between align-items-center border rounded p-2 mb-2 clickable">
              <span><input type={b.allow_multiple_services ? 'checkbox' : 'radio'} className="form-check-input me-2" checked={ids.includes(s.id)} onChange={() => toggle(s.id)} />
                <strong>{s.name}</strong> <span className="text-muted small">· {s.duration_minutes} min</span>
                {s.description && <div className="small text-muted ms-4">{s.description}</div>}</span>
              <span className="text-end"><div className="fw-semibold">{money(s.price)}</div>{Number(s.booking_fee) > 0 && <div className="small text-muted">fee {money(s.booking_fee)}</div>}</span>
            </label>))}
        </Section>
        <Section n="2" title="Choose a stylist (optional)" dim={!ids.length}>
          <select className="form-select" value={emp} onChange={(e) => setEmp(e.target.value)} disabled={!ids.length}>
            <option value="">Anyone available</option>
            {capable.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}
          </select>
        </Section>
        <Section n="3" title="Choose a date and time" dim={!ids.length}>
          <input type="date" className="form-control mb-2" style={{ maxWidth: 220 }} min={todayStr()} value={date} onChange={(e) => e.target.value && setDate(e.target.value)} disabled={!ids.length} />
          {ids.length > 0 && (slots === null ? <Spinner text="Finding available times…" /> : slots.length === 0 ?
            <div className="text-muted">{closed ? `We are closed on ${DAYS[(new Date(date + 'T12:00:00').getDay() + 6) % 7]}s.` : 'No times are available on this day. Please try another date.'}</div> :
            <div className="d-flex flex-wrap gap-2">{slots.map((s) => (
              <button key={s.start} className={`btn btn-sm slot-btn ${slot === s.start ? 'btn-brand' : 'btn-outline-secondary'}`} onClick={() => setSlot(s.start)}>{s.label}</button>))}</div>)}
        </Section>
        <Section n="4" title="Your details" dim={!slot}>
          <div className="row">
            <div className="col-sm-6"><Field label="Full name"><input className="form-control" disabled={!slot} value={c.full_name} onChange={(e) => setC({ ...c, full_name: e.target.value })} /></Field></div>
            <div className="col-sm-6"><Field label="Phone number"><input className="form-control" disabled={!slot} placeholder="0712 345 678" value={c.phone} onChange={(e) => setC({ ...c, phone: e.target.value })} /></Field></div>
          </div>
          <Field label="Email (optional)" className="mb-2"><input className="form-control" type="email" disabled={!slot} value={c.email} onChange={(e) => setC({ ...c, email: e.target.value })} /></Field>
        </Section>
        {ids.length > 0 && slot && <div className="cardx mb-3">
          <div className="d-flex justify-content-between"><span>Total price</span><strong>{money(total)}</strong></div>
          {fee > 0 && <><div className="d-flex justify-content-between"><span>Booking fee to pay now (part of the price)</span><strong>{money(fee)}</strong></div>
            <div className="d-flex justify-content-between text-muted"><span>Balance to pay at the salon</span><span>{money(total - fee)}</span></div></>}
          <div className="small text-muted mt-2">Cancel at least {b.cancellation_notice_hours}h before for a {b.early_cancel_refund_percent}% refund of the booking fee; later cancellations get {b.late_cancel_refund_percent}%; no-shows get {b.no_show_refund_percent}%.</div>
        </div>}
        {error && <div className="alert alert-danger">{error}</div>}
        <button className="btn btn-brand btn-lg w-100" disabled={busy || !slot || !c.full_name || !c.phone} onClick={submit}>{busy ? 'Booking…' : fee > 0 ? 'Continue to pay booking fee' : 'Confirm booking'}</button>
      </>)}
    </div>)
}
