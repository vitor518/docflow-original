import { useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { LogIn } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { errorMessage } from '../api/client'
import { Field } from '../components/ui'

export function Login() {
  const { user, login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await login(username, password)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={submit}>
        <img src="/logo-full.png" alt="DocFlow" />
        <h1>Bem-vindo ao DocFlow</h1>
        <p>Entre para acompanhar a digitalização dos seus documentos.</p>
        {error && <div className="form-error">{error}</div>}
        <Field label="Usuário">
          <input type="text" autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
        </Field>
        <Field label="Senha">
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button className="btn btn-accent" style={{ width: '100%', justifyContent: 'center' }} disabled={busy || !username || !password}>
          <LogIn size={16} /> {busy ? 'Entrando...' : 'Entrar'}
        </button>
      </form>
    </div>
  )
}
