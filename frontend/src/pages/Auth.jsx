import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth.jsx'
import { Field, useAction } from '../ui.jsx'

const Shell = ({ title, children }) => (
  <div className="d-flex justify-content-center align-items-center" style={{ minHeight: '100vh', padding: 16 }}>
    <div className="cardx" style={{ width: 420, maxWidth: '100%' }}>
      <div className="text-center mb-3"><div className="h3 text-brand mb-0">SmartBiz</div><div className="text-muted small">Manage → Understand → Act → Improve</div></div>
      <h1 className="h5 mb-3">{title}</h1>{children}
    </div></div>)

export function Login() {
  const { login } = useAuth()
  const [f, setF] = useState({ email: '', password: '' })
  const [run, busy, error] = useAction()
  return (<Shell title="Log in">
    <form onSubmit={(e) => { e.preventDefault(); run(() => login(f.email, f.password)) }}>
      {error && <div className="alert alert-danger py-2">{error.includes('No active account') ? 'Wrong email or password.' : error}</div>}
      <Field label="Email"><input className="form-control" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
      <Field label="Password"><input className="form-control" type="password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
      <button className="btn btn-brand w-100" disabled={busy}>{busy ? 'Logging in…' : 'Log in'}</button>
    </form>
    <div className="text-center mt-3 small">New business? <Link to="/register">Create an account</Link></div>
  </Shell>)
}

export function Register() {
  const { register } = useAuth()
  const [f, setF] = useState({ business_name: '', full_name: '', email: '', phone: '', password: '' })
  const [run, busy, error] = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (<Shell title="Create your business account">
    <form onSubmit={(e) => { e.preventDefault(); run(() => register(f)) }}>
      {error && <div className="alert alert-danger py-2">{error}</div>}
      <Field label="Business name"><input className="form-control" required value={f.business_name} onChange={set('business_name')} placeholder="e.g. Glow Beauty Studio" /></Field>
      <Field label="Your full name"><input className="form-control" required value={f.full_name} onChange={set('full_name')} /></Field>
      <div className="row"><div className="col-sm-6"><Field label="Email"><input className="form-control" type="email" required value={f.email} onChange={set('email')} /></Field></div>
        <div className="col-sm-6"><Field label="Phone"><input className="form-control" value={f.phone} onChange={set('phone')} placeholder="0712 345 678" /></Field></div></div>
      <Field label="Password" hint="At least 8 characters."><input className="form-control" type="password" minLength={8} required value={f.password} onChange={set('password')} /></Field>
      <button className="btn btn-brand w-100" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
    </form>
    <div className="text-center mt-3 small">Already registered? <Link to="/login">Log in</Link></div>
  </Shell>)
}
