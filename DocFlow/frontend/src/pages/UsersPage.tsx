import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { KeyRound, Pencil, Plus } from 'lucide-react'
import { errorMessage } from '../api/client'
import { createUser, fetchUsers, resetUserPassword, updateUser } from '../api/endpoints'
import type { ManagedUser, Role } from '../api/types'
import { Modal } from '../components/Modal'
import { useToast } from '../components/Toast'
import { Field, Spinner } from '../components/ui'
import { formatDateTime, roleLabel } from '../lib/format'

const ROLES: Role[] = ['ADMIN', 'OPERATOR', 'VIEWER']
const ROLE_HELP: Record<Role, string> = {
  ADMIN: 'Acesso total, incluindo configurações e usuários.',
  OPERATOR: 'Consulta e reclassifica documentos.',
  VIEWER: 'Somente consulta; não vê categorias restritas.',
}

function CreateModal({ onClose }: { onClose: () => void }) {
  const toast = useToast()
  const queryClient = useQueryClient()
  const [form, setForm] = useState({ username: '', fullName: '', password: '', role: 'VIEWER' as Role })
  const [error, setError] = useState('')
  const save = useMutation({
    mutationFn: () => createUser(form),
    onSuccess: () => {
      toast.success('Usuário criado.')
      queryClient.invalidateQueries({ queryKey: ['users'] })
      onClose()
    },
    onError: (e) => setError(errorMessage(e)),
  })
  return (
    <Modal
      title="Novo usuário"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn" disabled={save.isPending || !form.username || !form.fullName || form.password.length < 8} onClick={() => save.mutate()}>
            Criar
          </button>
        </>
      }
    >
      {error && <div className="form-error">{error}</div>}
      <Field label="Login" hint="Minúsculas, números, ponto, hífen ou _ (3 a 60).">
        <input type="text" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value.toLowerCase() })} />
      </Field>
      <Field label="Nome completo">
        <input type="text" value={form.fullName} onChange={(e) => setForm({ ...form, fullName: e.target.value })} />
      </Field>
      <Field label="Senha inicial" hint="Mínimo de 8 caracteres. O usuário pode trocá-la depois.">
        <input type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
      </Field>
      <Field label="Perfil" hint={ROLE_HELP[form.role]}>
        <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
          {ROLES.map((r) => <option key={r} value={r}>{roleLabel[r]}</option>)}
        </select>
      </Field>
    </Modal>
  )
}

function EditModal({ user, onClose }: { user: ManagedUser; onClose: () => void }) {
  const toast = useToast()
  const queryClient = useQueryClient()
  const [form, setForm] = useState({ fullName: user.fullName, role: user.role, active: user.active })
  const [error, setError] = useState('')
  const save = useMutation({
    mutationFn: () => updateUser(user.id, form),
    onSuccess: () => {
      toast.success('Usuário atualizado.')
      queryClient.invalidateQueries({ queryKey: ['users'] })
      onClose()
    },
    onError: (e) => setError(errorMessage(e)),
  })
  return (
    <Modal
      title={`Editar ${user.username}`}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn" disabled={save.isPending || !form.fullName} onClick={() => save.mutate()}>Salvar</button>
        </>
      }
    >
      {error && <div className="form-error">{error}</div>}
      <Field label="Nome completo">
        <input type="text" value={form.fullName} onChange={(e) => setForm({ ...form, fullName: e.target.value })} />
      </Field>
      <Field label="Perfil" hint={ROLE_HELP[form.role]}>
        <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
          {ROLES.map((r) => <option key={r} value={r}>{roleLabel[r]}</option>)}
        </select>
      </Field>
      <label className="check">
        <input type="checkbox" checked={form.active} onChange={(e) => setForm({ ...form, active: e.target.checked })} />
        Usuário ativo (desmarque para bloquear o acesso)
      </label>
    </Modal>
  )
}

function ResetModal({ user, onClose }: { user: ManagedUser; onClose: () => void }) {
  const toast = useToast()
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const save = useMutation({
    mutationFn: () => resetUserPassword(user.id, password),
    onSuccess: () => {
      toast.success(`Senha de ${user.username} redefinida.`)
      onClose()
    },
    onError: (e) => setError(errorMessage(e)),
  })
  return (
    <Modal
      title={`Redefinir senha de ${user.username}`}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn" disabled={save.isPending || password.length < 8} onClick={() => save.mutate()}>Redefinir</button>
        </>
      }
    >
      {error && <div className="form-error">{error}</div>}
      <Field label="Nova senha" hint="Mínimo de 8 caracteres. Informe-a ao usuário por um canal seguro.">
        <input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </Field>
    </Modal>
  )
}

export function UsersPage() {
  const { data, isLoading, isError, error } = useQuery({ queryKey: ['users'], queryFn: fetchUsers })
  const [modal, setModal] = useState<{ kind: 'create' } | { kind: 'edit' | 'reset'; user: ManagedUser } | null>(null)

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Usuários</h1>
          <p>Quem pode acessar o DocFlow e com qual perfil.</p>
        </div>
        <button className="btn btn-accent" onClick={() => setModal({ kind: 'create' })}>
          <Plus size={16} /> Novo usuário
        </button>
      </div>

      <div className="card">
        {isLoading && <Spinner />}
        {isError && <div className="form-error">{errorMessage(error)}</div>}
        {data && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Usuário</th><th>Perfil</th><th>Situação</th><th>Último acesso</th><th /></tr>
              </thead>
              <tbody>
                {data.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <div className="cell-main">{u.fullName}</div>
                      <div className="cell-sub">{u.username}</div>
                    </td>
                    <td><span className="badge badge-info">{roleLabel[u.role]}</span></td>
                    <td><span className={`badge ${u.active ? 'badge-ok' : 'badge-muted'}`}>{u.active ? 'Ativo' : 'Bloqueado'}</span></td>
                    <td>{formatDateTime(u.lastLoginAt)}</td>
                    <td style={{ whiteSpace: 'nowrap', textAlign: 'right' }}>
                      <button className="btn btn-ghost btn-sm" onClick={() => setModal({ kind: 'edit', user: u })}><Pencil size={14} /> Editar</button>{' '}
                      <button className="btn btn-ghost btn-sm" onClick={() => setModal({ kind: 'reset', user: u })}><KeyRound size={14} /> Senha</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {modal?.kind === 'create' && <CreateModal onClose={() => setModal(null)} />}
      {modal?.kind === 'edit' && <EditModal user={modal.user} onClose={() => setModal(null)} />}
      {modal?.kind === 'reset' && <ResetModal user={modal.user} onClose={() => setModal(null)} />}
    </>
  )
}
