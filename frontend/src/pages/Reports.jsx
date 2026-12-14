import { useState } from 'react'
import { api, download, errMsg, money, monthStart, todayStr } from '../api'
import { Empty, PageHeader, RangePicker, Spinner } from '../ui.jsx'

const REPORTS = [['financial', 'Financial performance'], ['revenue', 'Revenue'], ['expenses', 'Expenses'], ['profitability', 'Profitability'], ['debts', 'Outstanding debts'], ['services', 'Service performance'], ['appointments', 'Appointments'], ['employees', 'Employee performance']]

export default function Reports() {
  const t = todayStr(); const [r, setR] = useState({ from: monthStart(t), to: t }); const [name, setName] = useState('financial')
  const [rep, setRep] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('')
  const preview = async () => { setBusy(true); setErr(''); try { setRep((await api.get(`/api/reports/${name}/`, { params: r })).data) } catch (e) { setErr(errMsg(e)) } finally { setBusy(false) } }
  const exp = async (fmt) => { setErr(''); try { await download(`/api/reports/${name}/`, { ...r, format: fmt }, `smartbiz-${name}-${r.from}-to-${r.to}.${fmt}`) } catch (e) { setErr('Could not export this report.') } }
  const cell = (c) => typeof c === 'number' ? (Number.isInteger(c) ? c.toLocaleString() : c.toLocaleString(undefined, { maximumFractionDigits: 2 })) : c
  return (<>
    <PageHeader title="Reports" sub="Choose a report and date range, then view it or export to PDF or Excel" />
    <div className="cardx mb-3"><div className="d-flex flex-wrap gap-2 align-items-center">
      <select className="form-select form-select-sm" style={{ width: 220 }} value={name} onChange={(e) => { setName(e.target.value); setRep(null) }}>{REPORTS.map(([k, l]) => <option key={k} value={k}>{l} report</option>)}</select>
      <RangePicker from={r.from} to={r.to} onChange={(from, to) => { setR({ from, to }); setRep(null) }} />
      <button className="btn btn-brand btn-sm" onClick={preview} disabled={busy}>View report</button>
      <button className="btn btn-outline-dark btn-sm" onClick={() => exp('pdf')}>Export PDF</button><button className="btn btn-outline-dark btn-sm" onClick={() => exp('xlsx')}>Export Excel</button></div></div>
    {err && <div className="alert alert-danger py-2">{err}</div>}
    {busy && <Spinner />}
    {rep && !busy && <div className="cardx"><h5>{rep.title}</h5><div className="text-muted small mb-2">Period: {rep.period}</div>
      {rep.summary.length > 0 && <table className="table table-sm w-auto"><tbody>{rep.summary.map(([k, v]) => <tr key={k}><td className="fw-semibold">{k}</td><td>{v}</td></tr>)}</tbody></table>}
      {rep.rows.length === 0 ? <Empty title="No records for this period" /> : <div className="table-responsive"><table className="table table-sm table-striped"><thead><tr>{rep.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rep.rows.map((row, i) => <tr key={i}>{row.map((c, j) => <td key={j} className={typeof c === 'number' ? 'text-end' : ''}>{cell(c)}</td>)}</tr>)}</tbody></table></div>}
      <div className="small text-muted fst-italic mt-2">{rep.note}</div></div>}
  </>)
}
