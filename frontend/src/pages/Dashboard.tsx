import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { FolderSearch, RefreshCw, RotateCcw } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { errorMessage } from '../api/client'
import { fetchAlerts, fetchByCategory, fetchSummary, fetchTimeline, sendEngineCommand } from '../api/endpoints'
import type { EngineCommand } from '../api/types'
import { useToast } from '../components/Toast'
import { Spinner, StatCard } from '../components/ui'
import { formatDateTime, formatNumber, formatShortDate, timeAgo } from '../lib/format'

export function Dashboard() {
  const { hasRole } = useAuth()
  const toast = useToast()
  const queryClient = useQueryClient()

  const summary = useQuery({ queryKey: ['summary'], queryFn: fetchSummary, refetchInterval: 15_000 })
  const timeline = useQuery({ queryKey: ['timeline', 14], queryFn: () => fetchTimeline(14), refetchInterval: 60_000 })
  const byCategory = useQuery({ queryKey: ['by-category'], queryFn: fetchByCategory, refetchInterval: 60_000 })
  const alerts = useQuery({ queryKey: ['alerts'], queryFn: fetchAlerts })

  const command = useMutation({
    mutationFn: (type: EngineCommand) => sendEngineCommand(type),
    onSuccess: () => {
      toast.success('Comando enviado. O motor o executa em até 1 minuto.')
      queryClient.invalidateQueries({ queryKey: ['engine'] })
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  if (summary.isLoading) return <Spinner />
  if (summary.isError || !summary.data) return <div className="form-error">{errorMessage(summary.error)}</div>

  const s = summary.data
  const engine = s.engine
  const chartData = (timeline.data ?? []).map((t) => ({ ...t, label: formatShortDate(t.date) }))
  const diskLow = engine.diskFreeGb != null && engine.diskFreeGb < 10

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Dashboard</h1>
          <p>Visão geral do sistema de digitalização. Atualiza automaticamente.</p>
        </div>
      </div>

      <div className="grid grid-stats">
        <StatCard label="Processados hoje" value={formatNumber(s.todayProcessed)} hint="desde a meia-noite" tone="#7c3aed" />
        <StatCard label="Total processado" value={formatNumber(s.totalProcessed)} hint="documentos no sistema" tone="#4a1d96" />
        <StatCard
          label="Para revisar"
          value={formatNumber(s.needsReview)}
          hint="baixa confiança ou sem categoria"
          tone="#f97316"
          to="/documents?needsReview=true"
        />
        <StatCard
          label="Quarentena / falhas"
          value={formatNumber(s.failures)}
          hint="exigem atenção"
          tone="#ef4444"
          to="/documents?status=QUARANTINE"
        />
        <StatCard label="Duplicatas" value={formatNumber(s.duplicates)} hint="detectadas e separadas" tone="#d97706" to="/documents?status=DUPLICATE" />
      </div>

      <div className="grid grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-head">
            <h2>Atividade dos últimos 14 dias</h2>
          </div>
          <div style={{ height: 270 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e5e1f3" />
                <XAxis dataKey="label" tickLine={false} fontSize={12} />
                <YAxis allowDecimals={false} tickLine={false} axisLine={false} fontSize={12} />
                <Tooltip cursor={{ fill: '#f5f3ff' }} />
                <Legend />
                <Bar dataKey="processed" name="Processados" stackId="a" fill="#7c3aed" />
                <Bar dataKey="duplicates" name="Duplicatas" stackId="a" fill="#f97316" />
                <Bar dataKey="failures" name="Quarentena/falhas" stackId="a" fill="#ef4444" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <h2>Motor de processamento</h2>
            <span className={`badge ${engine.online ? 'badge-ok' : 'badge-bad'}`}>{engine.online ? 'Online' : 'Offline'}</span>
          </div>
          <div className="engine-row"><span className="muted">Último sinal</span><strong>{timeAgo(engine.lastHeartbeat)}</strong></div>
          <div className="engine-row"><span className="muted">Servidor</span><strong>{engine.hostname ?? '—'}</strong></div>
          <div className="engine-row"><span className="muted">Versão</span><strong>{engine.version ?? '—'}</strong></div>
          <div className="engine-row">
            <span className="muted">Fila de envio</span>
            <strong>{engine.pendingQueue === 0 ? 'vazia' : `${engine.pendingQueue} pendente(s)`}</strong>
          </div>
          <div className="engine-row">
            <span className="muted">Disco livre</span>
            <strong style={diskLow ? { color: 'var(--bad)' } : undefined}>
              {engine.diskFreeGb != null ? `${engine.diskFreeGb.toFixed(1)} GB` : '—'}
            </strong>
          </div>
          {hasRole('ADMIN') && (
            <div className="row-actions">
              <button className="btn btn-ghost btn-sm" disabled={command.isPending} onClick={() => command.mutate('RELOAD_CONFIG')}>
                <RefreshCw size={14} /> Recarregar config
              </button>
              <button className="btn btn-ghost btn-sm" disabled={command.isPending} onClick={() => command.mutate('RESCAN_INPUT')}>
                <FolderSearch size={14} /> Varrer entrada
              </button>
              <button className="btn btn-ghost btn-sm" disabled={command.isPending} onClick={() => command.mutate('REPROCESS_QUARANTINE')}>
                <RotateCcw size={14} /> Reprocessar quarentena
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-2b">
        <div className="card">
          <div className="card-head"><h2>Documentos por categoria</h2></div>
          {byCategory.data && byCategory.data.length > 0 ? (
            <div style={{ height: 240 }}>
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={byCategory.data} dataKey="total" nameKey="name" innerRadius={55} outerRadius={90} paddingAngle={2}>
                    {byCategory.data.map((c) => (
                      <Cell key={c.name} fill={c.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="empty">Ainda não há documentos processados.</div>
          )}
        </div>

        <div className="card">
          <div className="card-head"><h2>Alertas recentes</h2></div>
          {alerts.data && alerts.data.length > 0 ? (
            alerts.data.slice(0, 6).map((a) => (
              <div key={a.id} className={`alert-item ${a.read ? '' : 'unread'}`}>
                <span className={`badge ${a.level === 'ERROR' ? 'badge-bad' : a.level === 'WARNING' ? 'badge-warn' : 'badge-info'}`}>
                  {a.level === 'ERROR' ? 'Erro' : a.level === 'WARNING' ? 'Aviso' : 'Info'}
                </span>
                <div>
                  <div>{a.message}</div>
                  <div className="cell-sub">{formatDateTime(a.createdAt)}</div>
                </div>
              </div>
            ))
          ) : (
            <div className="empty">Nenhum alerta.</div>
          )}
        </div>
      </div>
    </>
  )
}
