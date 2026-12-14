import { useEffect, useState } from 'react'
import { api, download, errMsg, fmtDate, getList, money, monthStart, todayStr } from '../api'
import { useAuth } from '../auth.jsx'
import { Empty, Field, Load, Modal, PageHeader, RangePicker, StatusBadge, useAction, useConfirm, useLoad } from '../ui.jsx'

const viewFile = async (id) => {
  const r = await api.get(`/api/receipts/${id}/file/`, { responseType: 'blob' })
  window.open(URL.createObjectURL(r.data), '_blank')
}

function ExpenseForm({ expense, receipt, cats, methods, onClose, onDone }) {
  const ex = receipt?.extracted || {}
  const [f, setF] = useState(expense || {
    name: ex.merchant || '', amount: ex.total || '', category: receipt?.suggested_category_id || '', date_incurred: ex.date || todayStr(), method: methods[0], description: (ex.items || []).filter((i) => i.description).map((i) => `${i.description}${i.amount ? ` (${i.amount})` : ''}`).join('; '),
  })
  const [file, setFile] = useState(null); const [preview, setPreview] = useState('')
  const [run, busy, error] = useAction()
  useEffect(() => { if (receipt) api.get(`/api/receipts/${receipt.id}/file/`, { responseType: 'blob' }).then((r) => setPreview(URL.createObjectURL(r.data))).catch(() => {}) }, [receipt?.id])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const save = () => run(async () => {
    const body = { name: f.name, amount: f.amount, category: f.category, date_incurred: f.date_incurred, method: f.method, description: f.description }
    if (receipt) await api.post(`/api/receipts/${receipt.id}/confirm/`, body)
    else if (expense) await api.patch(`/api/expenses/${expense.id}/`, body)
    else { const fd = new FormData(); Object.entries(body).forEach(([k, v]) => fd.append(k, v)); if (file) fd.append('attachment', file); await api.post('/api/expenses/', fd) }
    onDone()
  })
  return (<Modal size={receipt ? 'modal-xl' : 'modal-lg'} title={receipt ? 'Review receipt details' : expense ? 'Edit expense' : 'Add expense'} onClose={onClose}
    footer={<><button className="btn btn-light" onClick={onClose}>Cancel</button><button className="btn btn-brand" disabled={busy || !f.name || !f.amount || !f.category} onClick={save}>{receipt ? 'Confirm and save expense' : 'Save expense'}</button></>}>
    <div className="row">
      {receipt && <div className="col-lg-5 mb-3">
        {preview ? (receipt.content_type === 'application/pdf' ? <iframe title="receipt" src={preview} style={{ width: '100%', height: 420 }} /> : <img src={preview} alt="receipt" className="img-fluid border rounded" />) : null}</div>}
      <div className={receipt ? 'col-lg-7' : 'col-12'}>
        {receipt?.status === 'failed' && <div className="alert alert-warning py-2">{receipt.error} Please type the details in.</div>}
        {receipt?.status === 'awaiting_verification' && <div className="alert alert-info py-2 small">These details were read automatically and <strong>may contain mistakes</strong>. Check them against the receipt. Nothing is saved until you confirm.{ex.notice && <div className="text-danger fw-semibold">{ex.notice}</div>}</div>}
        {error && <div className="alert alert-danger py-2">{error}</div>}
        <Field label="Expense name / supplier"><input className="form-control" value={f.name} onChange={set('name')} /></Field>
        <div className="row"><div className="col-6"><Field label="Amount (KSh)"><input type="number" min="0" step="0.01" className="form-control" value={f.amount} onChange={set('amount')} /></Field></div>
          <div className="col-6"><Field label="Date incurred"><input type="date" max={todayStr()} className="form-control" value={f.date_incurred} onChange={set('date_incurred')} /></Field></div></div>
        <div className="row"><div className="col-6"><Field label="Category" hint={receipt?.suggested_category ? `Suggested: ${receipt.suggested_category}` : ''}><select className="form-select" value={f.category} onChange={set('category')}><option value="">Choose…</option>{cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field></div>
          <div className="col-6"><Field label="Payment method"><select className="form-select" value={f.method} onChange={set('method')}>{methods.map((m) => <option key={m}>{m}</option>)}</select></Field></div></div>
        {receipt && ex.items?.length > 0 && <div className="small mb-2"><div className="fw-semibold">Items found</div>{ex.items.map((i, k) => <div key={k} className="d-flex justify-content-between"><span>{i.description}</span><span>{i.amount && money(i.amount)}</span></div>)}</div>}
        <Field label="Description"><textarea className="form-control" rows={2} value={f.description} onChange={set('description')} /></Field>
        {!receipt && !expense && <Field label="Receipt (optional photo or PDF)" className="mb-0"><input type="file" className="form-control" accept=".jpg,.jpeg,.png,.pdf" onChange={(e) => setFile(e.target.files[0])} /></Field>}
      </div></div>
  </Modal>)
}

export default function Expenses() {
  const { can } = useAuth(); const confirm = useConfirm(); const manage = can('manage_expenses')
  const t = todayStr(); const [r, setR] = useState({ from: monthStart(t), to: t }); const [cat, setCat] = useState('')
  const [modal, setModal] = useState(null); const [uploading, setUploading] = useState(false); const [msg, setMsg] = useState('')
  const s = useLoad(async () => ({
    expenses: await getList('/api/expenses/', { from: r.from, to: r.to, category: cat || undefined }),
    receipts: manage ? await getList('/api/receipts/') : [], cats: await getList('/api/expense-categories/'),
    methods: (await api.get('/api/business/settings/')).data.payment_methods,
  }), [r.from, r.to, cat])
  const upload = async (file) => {
    if (!file) return
    setUploading(true); setMsg('')
    try { const fd = new FormData(); fd.append('file', file); const rec = (await api.post('/api/receipts/', fd)).data; await s.reload(); setModal({ t: 'review', rec }) }
    catch (e) { setMsg(errMsg(e)) } finally { setUploading(false) }
  }
  const d = s.data
  const total = d ? d.expenses.reduce((a, e) => a + Number(e.amount), 0) : 0
  const del = async (e) => { if (await confirm(`Remove the expense “${e.name}” (${money(e.amount)})? It will no longer be counted in reports.`, 'Remove expense')) { try { await api.delete(`/api/expenses/${e.id}/`); s.reload() } catch (x) { setMsg(errMsg(x)) } } }
  return (<>
    <PageHeader title="Expenses" sub="Only confirmed expenses are counted in your reports">
      {manage && <><button className="btn btn-brand btn-sm" onClick={() => setModal({ t: 'new' })}>+ Add expense manually</button>
        <label className={`btn btn-outline-dark btn-sm mb-0 ${uploading ? 'disabled' : ''}`}>{uploading ? 'Reading receipt…' : 'Upload receipt'}<input type="file" hidden accept=".jpg,.jpeg,.png,.pdf" onChange={(e) => { upload(e.target.files[0]); e.target.value = '' }} /></label></>}
    </PageHeader>
    {msg && <div className="alert alert-danger py-2">{msg}</div>}
    <div className="d-flex flex-wrap gap-2 mb-3 align-items-center"><RangePicker from={r.from} to={r.to} onChange={(from, to) => setR({ from, to })} />
      <select className="form-select form-select-sm" style={{ width: 200 }} value={cat} onChange={(e) => setCat(e.target.value)}><option value="">All categories</option>{d?.cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
      <span className="ms-auto fw-semibold">Total confirmed: {money(total)}</span></div>
    <Load s={s}>{d && (<>
      {d.receipts.length > 0 && <div className="cardx mb-3 border-warning"><div className="fw-semibold mb-2">Receipts waiting for your review ({d.receipts.length})</div>
        {d.receipts.map((rc) => <div key={rc.id} className="d-flex justify-content-between align-items-center border-top py-2"><span>{rc.original_name} <StatusBadge status={rc.status} label={rc.status === 'failed' ? 'Extraction failed: enter manually' : rc.status_label} />{rc.extracted?.total && <span className="ms-2 text-muted">≈ {money(rc.extracted.total)}</span>}</span>
          <span><button className="btn btn-sm btn-brand me-1" onClick={() => setModal({ t: 'review', rec: rc })}>Review</button><button className="btn btn-sm btn-outline-secondary" onClick={async () => { await api.post(`/api/receipts/${rc.id}/discard/`); s.reload() }}>Discard</button></span></div>)}</div>}
      {d.expenses.length === 0 ? <Empty title="No expenses in this period" hint="Add an expense or upload a receipt to start tracking where your money goes." /> :
        <div className="cardx p-0 table-responsive"><table className="table mb-0 table-sm"><thead><tr><th>Date</th><th>Expense</th><th>Category</th><th>Method</th><th>Verification</th><th className="text-end">Amount</th><th /></tr></thead>
          <tbody>{d.expenses.map((e) => <tr key={e.id}><td>{fmtDate(e.date_incurred + 'T12:00:00+03:00')}</td><td>{e.name}</td><td>{e.category_name}</td><td>{e.method}</td>
            <td><span className={`badge ${e.source === 'receipt' ? 'bg-success' : 'bg-secondary'}`}>{e.verification}</span></td><td className="text-end">{money(e.amount)}</td>
            <td className="text-end text-nowrap">{e.receipt_id && <button className="btn btn-sm btn-link" onClick={() => viewFile(e.receipt_id)}>Receipt</button>}{manage && <><button className="btn btn-sm btn-link" onClick={() => setModal({ t: 'edit', e })}>Edit</button><button className="btn btn-sm btn-link text-danger" onClick={() => del(e)}>Remove</button></>}</td></tr>)}</tbody></table></div>}
    </>)}</Load>
    {modal && d && <ExpenseForm expense={modal.e} receipt={modal.rec} cats={d.cats} methods={d.methods} onClose={() => setModal(null)} onDone={() => { setModal(null); s.reload() }} />}
  </>)
}
