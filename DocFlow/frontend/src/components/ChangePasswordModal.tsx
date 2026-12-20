import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { changePassword } from '../api/endpoints'
import { errorMessage } from '../api/client'
import { Modal } from './Modal'
import { Field } from './ui'
import { useToast } from './Toast'

export function ChangePasswordModal({ onClose }: { onClose: () => void }) {
  const toast = useToast()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')

  const mutation = useMutation({
    mutationFn: () => changePassword(current, next),
    onSuccess: () => {
      toast.success('Senha alterada com sucesso.')
      onClose()
    },
    onError: (e) => setError(errorMessage(e)),
  })

  function submit() {
    setError('')
    if (next.length < 8) return setError('A nova senha precisa ter pelo menos 8 caracteres.')
    if (next !== confirm) return setError('A confirmação não confere com a nova senha.')
    mutation.mutate()
  }

  return (
    <Modal
      title="Alterar minha senha"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>
            Cancelar
          </button>
          <button className="btn" onClick={submit} disabled={mutation.isPending || !current || !next}>
            Salvar
          </button>
        </>
      }
    >
      {error && <div className="form-error">{error}</div>}
      <Field label="Senha atual">
        <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
      </Field>
      <Field label="Nova senha" hint="Mínimo de 8 caracteres.">
        <input type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
      </Field>
      <Field label="Confirmar nova senha">
        <input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
      </Field>
    </Modal>
  )
}
