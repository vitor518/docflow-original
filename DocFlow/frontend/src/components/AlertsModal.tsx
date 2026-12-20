import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import { fetchAlerts, markAlertsRead } from '../api/endpoints'
import type { AlertLevel } from '../api/types'
import { formatDateTime } from '../lib/format'
import { Modal } from './Modal'
import { Spinner } from './ui'

const icon: Record<AlertLevel, JSX.Element> = {
  INFO: <Info size={18} color="#4a1d96" />,
  WARNING: <AlertTriangle size={18} color="#d97706" />,
  ERROR: <AlertTriangle size={18} color="#dc2626" />,
}

export function AlertsModal({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: ['alerts'], queryFn: fetchAlerts })
  const readAll = useMutation({
    mutationFn: markAlertsRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts'] }),
  })
  const unread = data?.filter((a) => !a.read).length ?? 0

  return (
    <Modal
      title="Alertas do sistema"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-ghost" onClick={() => readAll.mutate()} disabled={unread === 0 || readAll.isPending}>
            <CheckCircle2 size={16} /> Marcar todos como lidos
          </button>
          <button className="btn" onClick={onClose}>
            Fechar
          </button>
        </>
      }
    >
      {isLoading && <Spinner />}
      {data && data.length === 0 && <div className="empty">Nenhum alerta. Está tudo certo por aqui.</div>}
      {data?.map((a) => (
        <div key={a.id} className={`alert-item ${a.read ? '' : 'unread'}`}>
          {icon[a.level]}
          <div>
            <div>{a.message}</div>
            <div className="cell-sub">{formatDateTime(a.createdAt)}</div>
          </div>
        </div>
      ))}
    </Modal>
  )
}
