import { useState } from 'react'
import { useAuth } from '../auth.jsx'
import { api, addDays, errMsg, fmtDate, fmtTime, getList, mondayOf, money, todayStr, toIso, DAYS } from '../api'
import { ClientPicker, EmployeeSelect, ServicePicker, totals } from '../components/Pickers.jsx'
import { Empty, Field, Load, Modal, PageHeader, StatusBadge, useAction, useConfirm, useLoad } from '../ui.jsx'

const useRefs = () => useLoad(async () => {
  const [services, employees, settings] = await Promise.all([getList('/api/services/'), api.get('/api/employees/', { params: { active: 1 } }).then((r) => r.data), api.get('/api/business/settings/').then((r) => r.data)])
  return { services, employees, settings }
}, [])

function SlotHelper({ date, ids, emp, onPick, current }) {
  const [slots, setSlots] = useState(null)
  const [run, busy, err] = useAction()
  return (<div className="mb-3">
    <button type="button" className="btn btn-sm btn-outline-secondary" disabled={!ids.length || busy} onClick={() => run(async () => setSlots((await api.get('/api/appointments/slots/', { params: { date, service_ids: ids.join(','), employee_id: emp || undefined } })).data))}>Show free times</button>
    {err && <span className="text-danger small ms-2">{err}</span>}
    {slots && (slots.length ? <div className="d-flex flex-wrap gap-1 mt-2">{slots.map((s) => <button type="button" key={s.start} className={`btn btn-sm ${current === s.label ? 'btn-brand' : 'btn-outline-secondary'}`} onClick={() => onPick(s.label)}>{s.label}</button>)}</div> : <div className="small text-muted mt-1">No free times that day (you can still enter a time manually).</div>)}
  </div>)
}

function BookingModal({ refs, onClose, onDone, initialDate }) {
  const { me } = useAuth()
  const [cl, setCl] = useState({})
  const [ids, setIds] = useState([])
  const [emp, setEmp] = useState('')
  const [date, setDate] = useState(initialDate)
  const [time, setTime] = useState('10:00')
  const [status, setStatus] = useState('provisional')
  const [feePaid, setFeePaid] = useState(false)
  const [pay, setPay] = useState({ amount: '', method: 'cash', reference: '' })
  const [notes, setNotes] = useState('')
  const [run, busy, error] = useAction()
  const { total, fee } = totals(refs.services, ids)
  const canConfirm = me.role === 'owner' || refs.settings.admin_can_confirm_unpaid
  const save = () => run(async () => {
    await api.post('/api/appointments/', { ...cl, service_ids: ids, employee: emp || null, starts_at: toIso(date, time), status, notes,
      fee_payment: feePaid ? { ...pay, amount: pay.amount || fee } : null })
    onDone()
  })
  return (<Modal title="New booking" size="modal-lg" onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button><button className="btn btn-brand" disabled={busy || !ids.length} onClick={save}>{busy ? 'Saving…' : 'Save appointment'}</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <ClientPicker onChange={setCl} />
    <Field label={refs.settings.allow_multiple_services ? 'Services' : 'Service'}><ServicePicker services={refs.services} value={ids} onChange={setIds} multiple={refs.settings.allow_multiple_services} /></Field>
    <div className="row"><div className="col-sm-4"><EmployeeSelect employees={refs.employees} value={emp} onChange={setEmp} anyLabel="Unassigned" /></div>
      <div className="col-sm-4"><Field label="Date"><input type="date" className="form-control" value={date} onChange={(e) => setDate(e.target.value)} /></Field></div>
      <div className="col-sm-4"><Field label="Time"><input type="time" className="form-control" value={time} onChange={(e) => setTime(e.target.value)} /></Field></div></div>
    <SlotHelper date={date} ids={ids} emp={emp} current={time} onPick={setTime} />
    <div className="cardx mb-3 py-2"><div className="d-flex justify-content-between"><span>Total price</span><strong>{money(total)}</strong></div>
      {fee > 0 && <div className="d-flex justify-content-between"><span>Booking fee required (part of the price)</span><strong>{money(fee)}</strong></div>}</div>
    {fee > 0 && <div className="border rounded p-2 mb-3">
      <label className="form-check"><input type="checkbox" className="form-check-input" checked={feePaid} onChange={(e) => { setFeePaid(e.target.checked); setPay({ ...pay, amount: fee }) }} /> <span className="form-check-label">Booking fee already received</span></label>
      {feePaid && <div className="row g-2 mt-1"><div className="col-4"><input className="form-control" type="number" value={pay.amount} onChange={(e) => setPay({ ...pay, amount: e.target.value })} /></div>
        <div className="col-4"><select className="form-select" value={pay.method} onChange={(e) => setPay({ ...pay, method: e.target.value })}>{refs.settings.payment_methods.map((m) => <option key={m}>{m}</option>)}</select></div>
        <div className="col-4"><input className="form-control" placeholder="M-Pesa code" value={pay.reference} onChange={(e) => setPay({ ...pay, reference: e.target.value })} /></div></div>}</div>}
    {!feePaid && <Field label="Booking status" hint={fee > 0 ? 'Leave the fee unpaid and keep the slot as pending, provisional, or confirm it yourself.' : ''}>
      <select className="form-select" value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="pending_payment">Pending payment</option><option value="provisional">Provisionally reserved</option>
        <option value="confirmed" disabled={fee > 0 && !canConfirm}>Confirmed{fee > 0 && !canConfirm ? ' (needs fee paid under your policy)' : ''}</option></select></Field>}
    <Field label="Notes" className="mb-0"><input className="form-control" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="e.g. booked by WhatsApp" /></Field>
  </Modal>)
}

function WalkInModal({ refs, onClose, onDone }) {
  const [cl, setCl] = useState({}); const [ids, setIds] = useState([]); const [emp, setEmp] = useState('')
  const [run, busy, error] = useAction()
  const { total } = totals(refs.services, ids)
  return (<Modal title="Walk-in client" onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button>
    <button className="btn btn-brand" disabled={busy || !ids.length} onClick={() => run(async () => { await api.post('/api/appointments/walk_in/', { ...cl, service_ids: ids, employee: emp || null }); onDone() })}>{busy ? 'Saving…' : 'Check in now'}</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <ClientPicker onChange={setCl} />
    <Field label="Service requested"><ServicePicker services={refs.services} value={ids} onChange={setIds} multiple={refs.settings.allow_multiple_services} /></Field>
    <EmployeeSelect employees={refs.employees} value={emp} onChange={setEmp} anyLabel="Assign first available" />
    <div className="text-muted small">Arrival time is recorded automatically. Total: <strong>{money(total)}</strong></div>
  </Modal>)
}

export function PayModal({ appt, settings, onClose, onDone }) {
  const feeLeft = Number(appt.fee_outstanding), bal = Number(appt.balance)
  const isFee = ['pending_payment', 'provisional', 'confirmed'].includes(appt.status) && feeLeft > 0
  const [p, setP] = useState({ amount: isFee ? feeLeft : bal, method: 'cash', reference: '', note: '' })
  const [run, busy, error] = useAction()
  return (<Modal title={`Record payment · ${appt.client_name}`} onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button>
    <button className="btn btn-brand" disabled={busy || !(Number(p.amount) > 0)} onClick={() => run(async () => { await api.post('/api/payments/', { appointment: appt.id, ...p, kind: isFee ? 'booking_fee' : appt.status === 'completed' ? 'debt_repayment' : 'service_payment' }); onDone() })}>{busy ? 'Saving…' : 'Record payment'}</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <div className="small text-muted mb-2">Total {money(appt.total_price)} · paid {money(appt.paid)} · balance {money(bal)}{isFee && ` · booking fee still due ${money(feeLeft)}`}</div>
    <Field label="Amount (KSh)"><input type="number" className="form-control" value={p.amount} onChange={(e) => setP({ ...p, amount: e.target.value })} /></Field>
    <Field label="Method"><select className="form-select" value={p.method} onChange={(e) => setP({ ...p, method: e.target.value })}>{settings.payment_methods.map((m) => <option key={m}>{m}</option>)}</select></Field>
    <Field label="M-Pesa code / reference" hint="Each code can only be used once."><input className="form-control text-uppercase" value={p.reference} onChange={(e) => setP({ ...p, reference: e.target.value })} /></Field>
  </Modal>)
}

function CancelModal({ appt, kind, settings, onClose, onDone }) {
  const [reason, setReason] = useState(''); const [pct, setPct] = useState('')
  const [res, setRes] = useState(null); const [run, busy, error] = useAction()
  const paid = Number(appt.paid)
  if (res) return <Modal title="Done" onClose={onDone} footer={<button className="btn btn-brand" onClick={onDone}>OK</button>}>
    {Number(res.paid) > 0 ? <>Booking fee policy applied: <strong>{money(res.refunded)}</strong> refunded (record the actual pay-back to the client), <strong>{money(res.kept)}</strong> kept by the business.</> : 'Nothing had been paid, so no refund applies.'}</Modal>
  return (<Modal title={kind === 'no_show' ? 'Mark as no-show' : 'Cancel appointment'} onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Go back</button>
    <button className="btn btn-danger" disabled={busy} onClick={() => run(async () => { const r = await api.post(`/api/appointments/${appt.id}/${kind === 'no_show' ? 'no_show' : 'cancel'}/`, { reason, refund_percent: pct }); setRes(r.data.policy_result) })}>{busy ? 'Saving…' : 'Confirm'}</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <p>{appt.client_name} · {fmtDate(appt.starts_at)} {fmtTime(appt.starts_at)}</p>
    {paid > 0 && <div className="alert alert-info py-2 small">{money(paid)} has been paid. Policy: cancel with {settings.cancellation_notice_hours}h+ notice → {settings.early_cancel_refund_percent}% refund; later → {settings.late_cancel_refund_percent}%; no-show → {settings.no_show_refund_percent}%.</div>}
    {kind !== 'no_show' && <Field label="Reason (optional)"><input className="form-control" value={reason} onChange={(e) => setReason(e.target.value)} /></Field>}
    {paid > 0 && <Field label="Override refund percentage (optional)" hint="Leave empty to apply your policy automatically."><input type="number" min="0" max="100" className="form-control" value={pct} onChange={(e) => setPct(e.target.value)} /></Field>}
  </Modal>)
}

function RescheduleModal({ appt, refs, onClose, onDone }) {
  const [date, setDate] = useState(appt.starts_at.slice(0, 10)); const [time, setTime] = useState(fmtTime(appt.starts_at)); const [emp, setEmp] = useState(appt.employee || '')
  const [run, busy, error] = useAction()
  return (<Modal title="Reschedule" onClose={onClose} footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button>
    <button className="btn btn-brand" disabled={busy} onClick={() => run(async () => { await api.post(`/api/appointments/${appt.id}/reschedule/`, { starts_at: toIso(date, time), employee: emp || null }); onDone() })}>Save</button></>}>
    {error && <div className="alert alert-danger py-2">{error}</div>}
    <div className="row"><div className="col-6"><Field label="Date"><input type="date" className="form-control" value={date} onChange={(e) => setDate(e.target.value)} /></Field></div>
      <div className="col-6"><Field label="Time"><input type="time" className="form-control" value={time} onChange={(e) => setTime(e.target.value)} /></Field></div></div>
    <EmployeeSelect employees={refs.employees} value={emp} onChange={setEmp} anyLabel="Keep current" />
    <SlotHelper date={date} ids={appt.services.map((s) => s.service)} emp={emp} current={time} onPick={setTime} />
  </Modal>)
}

function ApptCard({ a, can, refs, act, setModal }) {
  const bal = Number(a.balance), feeLeft = Number(a.fee_outstanding)
  const B = (label, onClick, cls = 'btn-outline-dark') => <button key={label} className={`btn btn-sm ${cls}`} onClick={onClick}>{label}</button>
  const mb = can('manage_bookings'), rp = can('record_payments')
  const buttons = []
  if (['pending_payment', 'provisional'].includes(a.status) && mb) buttons.push(B('Confirm', () => (Number(a.fee_outstanding) > 0 ? setModal({ t: 'confirm', a }) : act(a, 'confirm')), 'btn-brand'))
  if (['provisional', 'confirmed'].includes(a.status)) buttons.push(B('Check in', () => act(a, 'check_in'), 'btn-brand'))
  if (a.status === 'checked_in') buttons.push(B('Start service', () => act(a, 'start'), 'btn-brand'))
  if (a.status === 'in_progress') buttons.push(B('Mark completed', () => act(a, 'complete'), 'btn-success'))
  if (a.status === 'completed' && bal > 0 && !a.payment_flagged_at && !rp) buttons.push(B('Notify: payment due', () => act(a, 'flag_payment')))
  if (rp && !['cancelled', 'no_show', 'expired'].includes(a.status) && (bal > 0)) buttons.push(B(a.status === 'completed' ? 'Record payment' : 'Record payment / fee', () => setModal({ t: 'pay', a })))
  if (mb && ['pending_payment', 'provisional', 'confirmed'].includes(a.status)) {
    buttons.push(B('Reschedule', () => setModal({ t: 'resched', a })))
    buttons.push(B('Cancel', () => setModal({ t: 'cancel', a }), 'btn-outline-danger'))
  }
  if (mb && ['provisional', 'confirmed'].includes(a.status)) buttons.push(B('No-show', () => setModal({ t: 'no_show', a }), 'btn-outline-danger'))
  return (<div className="cardx mb-2"><div className="d-flex flex-wrap justify-content-between gap-2">
    <div><div className="fw-semibold">{fmtTime(a.starts_at)} – {fmtTime(a.ends_at)} · {a.client_name} <span className="text-muted small">{a.client_phone}</span></div>
      <div>{a.services.map((s) => s.service_name).join(', ')} <span className="text-muted small">with {a.employee_name || 'unassigned'} · {a.source.replace('_', '-')}</span></div>
      {a.notes && <div className="small text-muted">{a.notes}</div>}</div>
    <div className="text-end"><StatusBadge status={a.status} label={a.status_label} />
      {a.payment_flagged_at && <div className="badge bg-warning text-dark ms-1">Payment due</div>}
      {can('view_finances', 'record_payments', 'manage_bookings') && <div className="small mt-1">{money(a.total_price)} · paid {money(a.paid)}{bal > 0 && <span className={a.status === 'completed' ? 'text-danger fw-semibold' : ''}> · owes {money(bal)}</span>}{feeLeft > 0 && ['pending_payment', 'provisional'].includes(a.status) && <div className="text-warning-emphasis">fee due {money(feeLeft)}</div>}</div>}</div></div>
    {buttons.length > 0 && <div className="d-flex flex-wrap gap-1 mt-2">{buttons}</div>}</div>)
}

export default function Appointments() {
  const { can, me } = useAuth()
  const [date, setDate] = useState(todayStr()); const [view, setView] = useState('day'); const [status, setStatus] = useState('')
  const [modal, setModal] = useState(null); const [msg, setMsg] = useState('')
  const refs = useRefs()
  const from = view === 'week' ? mondayOf(date) : date, to = view === 'week' ? addDays(from, 6) : date
  const s = useLoad(() => getList('/api/appointments/', { from, to, status: status || undefined }), [from, to, status])
  const done = () => { setModal(null); s.reload() }
  const act = async (a, name) => { try { await api.post(`/api/appointments/${a.id}/${name}/`); setMsg(''); s.reload() } catch (e) { setMsg(errMsg(e)) } }
  const doConfirm = async (a, override) => { try { await api.post(`/api/appointments/${a.id}/confirm/`, { override }); setModal(null); s.reload() } catch (e) { setMsg(errMsg(e)); setModal(null) } }
  const list = s.data || []
  const mine = !can('manage_bookings')
  return (<>
    <PageHeader title={mine ? 'My appointments' : 'Appointments'} sub={mine ? 'Appointments assigned to you' : 'Scheduled appointments, walk-ins and check-ins'}>
      {(can('manage_bookings')) && <button className="btn btn-brand btn-sm" onClick={() => setModal({ t: 'new' })}>+ New booking</button>}
      {can('manage_bookings', 'register_walkins') && <button className="btn btn-outline-dark btn-sm" onClick={() => setModal({ t: 'walk' })}>+ Walk-in</button>}
    </PageHeader>
    <div className="d-flex flex-wrap gap-2 mb-3 align-items-center">
      <div className="btn-group btn-group-sm"><button className="btn btn-outline-secondary" onClick={() => setDate(addDays(date, view === 'week' ? -7 : -1))}>‹</button>
        <button className="btn btn-outline-secondary" onClick={() => setDate(todayStr())}>Today</button><button className="btn btn-outline-secondary" onClick={() => setDate(addDays(date, view === 'week' ? 7 : 1))}>›</button></div>
      <input type="date" className="form-control form-control-sm" style={{ width: 160 }} value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
      <div className="btn-group btn-group-sm">{['day', 'week'].map((v) => <button key={v} className={`btn ${view === v ? 'btn-dark' : 'btn-outline-dark'}`} onClick={() => setView(v)}>{v === 'day' ? 'Day' : 'Week'}</button>)}</div>
      <select className="form-select form-select-sm" style={{ width: 170 }} value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All statuses</option>{['pending_payment', 'provisional', 'confirmed', 'checked_in', 'in_progress', 'completed', 'cancelled', 'no_show'].map((x) => <option key={x} value={x}>{x.replace('_', ' ')}</option>)}</select>
      <span className="text-muted small">{view === 'week' ? `${fmtDate(from + 'T12:00:00+03:00')} – ${fmtDate(to + 'T12:00:00+03:00')}` : fmtDate(date + 'T12:00:00+03:00')}</span>
    </div>
    {msg && <div className="alert alert-danger py-2" onClick={() => setMsg('')}>{msg}</div>}
    <Load s={s}>{!refs.data ? null : view === 'day' ? (
      list.length === 0 ? <Empty title="No appointments on this day" hint={mine ? 'Appointments assigned to you will appear here.' : 'Create a booking or register a walk-in to get started.'} /> :
        list.map((a) => <ApptCard key={a.id} a={a} can={can} refs={refs.data} act={act} setModal={setModal} />)
    ) : (
      <div className="row g-2">{DAYS.map((dn, i) => { const d = addDays(from, i); const items = list.filter((a) => new Date(a.starts_at).toLocaleDateString('en-CA', { timeZone: 'Africa/Nairobi' }) === d)
        return (<div className="col-12 col-md" key={d} style={{ minWidth: 140 }}><div className={`cardx p-2 h-100 ${d === todayStr() ? 'border-success' : ''}`}>
          <div className="fw-semibold small clickable" onClick={() => { setDate(d); setView('day') }}>{dn} {d.slice(8)} <span className="badge bg-light text-dark">{items.length}</span></div>
          {items.map((a) => <div key={a.id} className="small border-top pt-1 mt-1 clickable" onClick={() => { setDate(d); setView('day') }}><strong>{fmtTime(a.starts_at)}</strong> {a.client_name}<div><StatusBadge status={a.status} label={a.status_label} /></div></div>)}</div></div>) })}</div>)}</Load>

    {modal?.t === 'new' && refs.data && <BookingModal refs={refs.data} initialDate={date} onClose={() => setModal(null)} onDone={done} />}
    {modal?.t === 'walk' && refs.data && <WalkInModal refs={refs.data} onClose={() => setModal(null)} onDone={() => { setDate(todayStr()); done() }} />}
    {modal?.t === 'pay' && <PayModal appt={modal.a} settings={refs.data.settings} onClose={() => setModal(null)} onDone={done} />}
    {['cancel', 'no_show'].includes(modal?.t) && <CancelModal appt={modal.a} kind={modal.t} settings={refs.data.settings} onClose={() => setModal(null)} onDone={done} />}
    {modal?.t === 'resched' && <RescheduleModal appt={modal.a} refs={refs.data} onClose={() => setModal(null)} onDone={done} />}
    {modal?.t === 'confirm' && (
      <Modal title="Confirm without the booking fee?" onClose={() => setModal(null)} footer={<><button className="btn btn-light" onClick={() => setModal(null)}>Go back</button>
        <button className="btn btn-warning" onClick={() => doConfirm(modal.a, true)}>Confirm anyway</button></>}>
        The booking fee of <strong>{money(modal.a.fee_outstanding)}</strong> has not been paid and verified. {me.role === 'owner' || refs.data.settings.admin_can_confirm_unpaid ? 'Your booking policy lets authorised staff confirm anyway. The unpaid fee stays on record.' : 'Your booking policy does not allow confirming without the fee. Record the payment first.'}
      </Modal>)}
  </>)
}
