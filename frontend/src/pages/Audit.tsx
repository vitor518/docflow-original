import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { errorMessage } from '../api/client'
import { fetchAudit } from '../api/endpoints'
import { Pagination, Spinner } from '../components/ui'
import { formatDateTime } from '../lib/format'

/** Rótulos legíveis das ações registradas pelo backend (AuditService). */
const ACTION_LABEL: Record<string, string> = {
  LOGIN: 'Login',
  LOGIN_FALHOU: 'Login falhou',
  LOGIN_BLOQUEADO: 'Login bloqueado (muitas tentativas)',
  SENHA_ALTERADA: 'Senha alterada',
  SENHA_REDEFINIDA_POR_ADMIN: 'Senha redefinida por administrador',
  USUARIO_CRIADO: 'Usuário criado',
  USUARIO_ALTERADO: 'Usuário alterado',
  CATEGORIA_CRIADA: 'Categoria criada',
  CATEGORIA_ALTERADA: 'Categoria alterada',
  CATEGORIA_EXCLUIDA: 'Categoria excluída',
  CONFIGURACAO_ALTERADA: 'Configuração alterada',
  DOCUMENTO_VISUALIZADO: 'Documento visualizado',
  DOCUMENTO_BAIXADO: 'Documento baixado',
  DOCUMENTO_RECLASSIFICADO: 'Documento reclassificado',
  DOCUMENTO_RECLASSIFICACAO_NEGADA: 'Reclassificação negada',
}

export function Audit() {
  const [actor, setActor] = useState('')
  const [action, setAction] = useState('')
  const [page, setPage] = useState(0)
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['audit', actor, action, page],
    queryFn: () => fetchAudit({ actor, action, page }),
    placeholderData: (previous) => previous,
  })

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Auditoria</h1>
          <p>Quem fez o quê, quando e de onde. O registro é somente de inclusão: não pode ser editado pelo sistema.</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <input
            type="text"
            placeholder="Filtrar por usuário (login exato)"
            value={actor}
            onChange={(e) => { setActor(e.target.value.trim()); setPage(0) }}
          />
          <select value={action} onChange={(e) => { setAction(e.target.value); setPage(0) }}>
            <option value="">Todas as ações</option>
            {Object.entries(ACTION_LABEL).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="card">
        {isLoading && <Spinner />}
        {isError && <div className="form-error">{errorMessage(error)}</div>}
        {data && data.content.length === 0 && <p>Nenhum registro para este filtro.</p>}
        {data && data.content.length > 0 && (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Quando</th><th>Usuário</th><th>Ação</th><th>Alvo</th><th>Detalhes</th><th>Origem</th></tr>
                </thead>
                <tbody>
                  {data.content.map((e) => (
                    <tr key={e.id}>
                      <td style={{ whiteSpace: 'nowrap' }}>{formatDateTime(e.occurredAt)}</td>
                      <td>{e.actor}</td>
                      <td>
                        <span className={`badge ${e.success ? 'badge-info' : 'badge-bad'}`}>
                          {ACTION_LABEL[e.action] ?? e.action}
                        </span>
                      </td>
                      <td>{e.targetType ? `${e.targetType} ${e.targetId ?? ''}` : '—'}</td>
                      <td>{e.details ?? '—'}</td>
                      <td>{e.ip ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={data.page} totalPages={data.totalPages} totalElements={data.totalElements} onChange={setPage} />
          </>
        )}
      </div>
    </>
  )
}
