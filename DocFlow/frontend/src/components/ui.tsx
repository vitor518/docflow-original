import type { DocumentStatus } from '../api/types'
import { statusLabel, statusTone } from '../lib/format'
import { Link } from 'react-router-dom'
import type { ReactNode } from 'react'

export function Spinner() {
  return <div className="spinner" aria-label="Carregando" />
}

export function StatusBadge({ status }: { status: DocumentStatus }) {
  return <span className={`badge badge-${statusTone[status]}`}>{statusLabel[status]}</span>
}

export function CategoryChip({ name, color }: { name: string; color: string }) {
  return (
    <span className="chip" style={{ ['--c' as string]: color }}>
      <i />
      {name}
    </span>
  )
}

export function Confidence({ value }: { value: number }) {
  const pct = Math.round(value * 100)
  return (
    <span title={`Confiança da classificação: ${pct}%`}>
      <span className={`meter ${value < 0.6 ? 'low' : ''}`}>
        <span style={{ width: `${pct}%` }} />
      </span>{' '}
      <span className="muted">{pct}%</span>
    </span>
  )
}

interface StatProps {
  label: string
  value: string | number
  hint?: string
  tone?: string
  to?: string
}

export function StatCard({ label, value, hint, tone, to }: StatProps) {
  const body: ReactNode = (
    <>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
      {hint && <span className="stat-hint">{hint}</span>}
    </>
  )
  const style = tone ? { ['--tone' as string]: tone } : undefined
  return to ? (
    <Link to={to} className="card stat" style={style}>
      {body}
    </Link>
  ) : (
    <div className="card stat" style={style}>
      {body}
    </div>
  )
}

export function Field({ label, hint, error, children }: { label: string; hint?: string; error?: string; children: ReactNode }) {
  return (
    <div className="field">
      <label>{label}</label>
      {children}
      {hint && !error && <small>{hint}</small>}
      {error && <small className="err">{error}</small>}
    </div>
  )
}

interface PaginationProps {
  page: number
  totalPages: number
  totalElements: number
  onChange: (page: number) => void
}

export function Pagination({ page, totalPages, totalElements, onChange }: PaginationProps) {
  return (
    <div className="pagination">
      <span className="muted">{totalElements.toLocaleString('pt-BR')} resultado(s)</span>
      <div className="flex">
        <button className="btn btn-ghost btn-sm" disabled={page <= 0} onClick={() => onChange(page - 1)}>
          Anterior
        </button>
        <span className="muted">
          Página {totalPages === 0 ? 0 : page + 1} de {totalPages}
        </span>
        <button className="btn btn-ghost btn-sm" disabled={page + 1 >= totalPages} onClick={() => onChange(page + 1)}>
          Próxima
        </button>
      </div>
    </div>
  )
}
