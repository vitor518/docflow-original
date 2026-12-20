import type { DocumentStatus, Role } from '../api/types'

const dateTime = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
const dateOnly = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit' })
const number = new Intl.NumberFormat('pt-BR')

export const formatDateTime = (iso?: string | null) => (iso ? dateTime.format(new Date(iso)) : '—')
export const formatShortDate = (isoDate: string) => dateOnly.format(new Date(`${isoDate}T12:00:00`))
export const formatNumber = (n: number) => number.format(n)

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** "há 3 min", "há 2 h"... para o último sinal do motor. */
export function timeAgo(iso?: string | null): string {
  if (!iso) return 'nunca'
  const seconds = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  if (seconds < 60) return 'agora há pouco'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `há ${minutes} min`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `há ${hours} h`
  return `há ${Math.round(hours / 24)} d`
}

export const statusLabel: Record<DocumentStatus, string> = {
  PROCESSED: 'Processado',
  DUPLICATE: 'Duplicata',
  QUARANTINE: 'Quarentena',
  FAILED: 'Falha',
  ARCHIVED: 'Arquivado',
}

export const statusTone: Record<DocumentStatus, 'ok' | 'warn' | 'bad' | 'muted'> = {
  PROCESSED: 'ok',
  DUPLICATE: 'warn',
  QUARANTINE: 'bad',
  FAILED: 'bad',
  ARCHIVED: 'muted',
}

export const roleLabel: Record<Role, string> = {
  ADMIN: 'Administrador',
  OPERATOR: 'Operador',
  VIEWER: 'Leitor',
}

export interface ExtractedFields {
  cnpj?: string[]
  numero_nota?: string
  valor_total?: string
  datas?: string[]
}

/** Interpreta o JSON de campos extraídos pelo motor; devolve {} se vazio ou inválido (nunca lança). */
export function parseFields(json?: string | null): ExtractedFields {
  if (!json) return {}
  try {
    const v = JSON.parse(json)
    return v && typeof v === 'object' ? (v as ExtractedFields) : {}
  } catch {
    return {}
  }
}

export function formatMoney(decimal: string): string {
  const n = Number(decimal)
  return Number.isFinite(n) ? n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) : decimal
}

export function formatIsoDate(iso: string): string {
  const [y, m, d] = iso.split('-')
  return y && m && d ? `${d}/${m}/${y}` : iso
}
