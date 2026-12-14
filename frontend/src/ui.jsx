import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { errMsg, money } from './api'

export function useLoad(fn, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: '' })
  const seq = useRef(0)
  const reload = useCallback(async () => {
    const my = ++seq.current
    setState((s) => ({ ...s, loading: true, error: '' }))
    try { const data = await fn(); if (my === seq.current) setState({ data, loading: false, error: '' }) }
    catch (e) { if (my === seq.current) setState({ data: null, loading: false, error: errMsg(e) }) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  useEffect(() => { reload() }, [reload])
  return { ...state, reload }
}

export const Spinner = ({ text = 'Loading…' }) => (
  <div className="empty"><div className="spinner-border spinner-border-sm text-secondary me-2" />{text}</div>
)
export const Empty = ({ title, hint, children }) => (
  <div className="empty"><div className="fw-semibold">{title}</div>{hint && <div className="small">{hint}</div>}{children}</div>
)
export const ErrorBox = ({ error, onRetry }) => error ? (
  <div className="alert alert-danger d-flex justify-content-between align-items-center">
    <span>{error}</span>{onRetry && <button className="btn btn-sm btn-outline-danger" onClick={onRetry}>Try again</button>}
  </div>) : null

export const Load = ({ s, children, empty }) => s.loading && !s.data ? <Spinner /> : s.error ? <ErrorBox error={s.error} onRetry={s.reload} /> : empty ? empty : children

export function Modal({ title, onClose, children, footer, size = '' }) {
  useEffect(() => { const h = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h) }, [onClose])
  return (<>
    <div className="modal d-block" tabIndex="-1" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal-dialog modal-dialog-scrollable ${size}`}>
        <div className="modal-content">
          <div className="modal-header"><h5 className="modal-title">{title}</h5><button type="button" className="btn-close" onClick={onClose} aria-label="Close" /></div>
          <div className="modal-body">{children}</div>
          {footer && <div className="modal-footer">{footer}</div>}
        </div>
      </div>
    </div>
    <div className="modal-backdrop show" />
  </>)
}

const ConfirmCtx = createContext(null)
export const useConfirm = () => useContext(ConfirmCtx)
export function ConfirmProvider({ children }) {
  const [q, setQ] = useState(null)
  const confirm = useCallback((message, yes = 'Yes, continue') => new Promise((res) => setQ({ message, yes, res })), [])
  const done = (v) => { q.res(v); setQ(null) }
  return (<ConfirmCtx.Provider value={confirm}>
    {children}
    {q && <Modal title="Please confirm" onClose={() => done(false)} footer={<>
      <button className="btn btn-light" onClick={() => done(false)}>Go back</button>
      <button className="btn btn-brand" onClick={() => done(true)}>{q.yes}</button></>}>{q.message}</Modal>}
  </ConfirmCtx.Provider>)
}

const BADGE = {
  pending_payment: 'warning text-dark', provisional: 'info text-dark', confirmed: 'primary', checked_in: 'secondary',
  in_progress: 'dark', completed: 'success', cancelled: 'danger', no_show: 'danger', expired: 'secondary',
  pending: 'warning text-dark', verified: 'success', failed: 'danger', refunded: 'secondary', partially_refunded: 'secondary',
  awaiting_verification: 'warning text-dark', processing: 'info text-dark', confirmed_receipt: 'success',
}
export const StatusBadge = ({ status, label }) => (
  <span className={`badge bg-${BADGE[status] || 'secondary'}`}>{label || status.replace(/_/g, ' ')}</span>)

export const StatCard = ({ label, value, hint, tone, plain }) => (
  <div className="stat"><div className="label">{label}</div>
    <div className={`value ${tone || ''}`}>{typeof value === 'number' && !plain ? money(value) : value}</div>
    {hint && <div className="hint">{hint}</div>}</div>)
    
export const Field = ({ label, children, hint, className = 'mb-3' }) => (
  <div className={className}><label className="form-label fw-semibold small mb-1">{label}</label>{children}{hint && <div className="form-text">{hint}</div>}</div>)

export const PageHeader = ({ title, sub, children }) => (
  <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
    <div><h2 className="h4 mb-0">{title}</h2>{sub && <div className="text-muted small">{sub}</div>}</div>
    <div className="d-flex gap-2 flex-wrap">{children}</div></div>)

// Runs an async action, showing an error and a busy state. Returns [run, busy, error, clearError]
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async (fn) => {
    setBusy(true); setError('')
    try { return await fn() } catch (e) { setError(errMsg(e)); return undefined } finally { setBusy(false) }
  }
  return [run, busy, error, setError]
}

export const RangePicker = ({ from, to, onChange }) => (
  <div className="d-flex gap-2 align-items-center flex-wrap">
    <input type="date" className="form-control form-control-sm" style={{ width: 150 }} value={from} max={to} onChange={(e) => e.target.value && onChange(e.target.value, to)} />
    <span className="text-muted small">to</span>
    <input type="date" className="form-control form-control-sm" style={{ width: 150 }} value={to} min={from} onChange={(e) => e.target.value && onChange(from, e.target.value)} />
  </div>)
