import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Search, X } from 'lucide-react'
import { errorMessage } from '../api/client'
import { fetchCategories, fetchDocuments } from '../api/endpoints'
import type { DocumentFilters, DocumentStatus } from '../api/types'
import { DocumentDrawer } from '../components/DocumentDrawer'
import { CategoryChip, Confidence, Pagination, Spinner, StatusBadge } from '../components/ui'
import { formatBytes, formatDateTime, statusLabel } from '../lib/format'
import { useDebounced } from '../lib/hooks'

const PAGE_SIZE = 20

export function Documents() {
  const [params, setParams] = useSearchParams()
  const [selected, setSelected] = useState<number | null>(null)
  const [search, setSearch] = useState(params.get('q') ?? '')
  const debouncedSearch = useDebounced(search)

  const filters: DocumentFilters = {
    q: params.get('q') ?? '',
    status: (params.get('status') ?? '') as DocumentStatus | '',
    categoryId: params.get('categoryId') ? Number(params.get('categoryId')) : '',
    from: params.get('from') ?? '',
    to: params.get('to') ?? '',
    needsReview: params.get('needsReview') === 'true',
    page: Number(params.get('page') ?? 0),
    size: PAGE_SIZE,
  }

  function update(patch: Record<string, string | undefined>) {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(patch)) {
      if (value) next.set(key, value)
      else next.delete(key)
    }
    if (!('page' in patch)) next.delete('page') // qualquer filtro novo volta para a página 1
    setParams(next, { replace: true })
  }

  useEffect(() => {
    if (debouncedSearch !== (params.get('q') ?? '')) update({ q: debouncedSearch || undefined })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearch])

  const categories = useQuery({ queryKey: ['categories'], queryFn: fetchCategories })
  const documents = useQuery({
    queryKey: ['documents', filters],
    queryFn: () => fetchDocuments(filters),
    placeholderData: keepPreviousData,
  })

  const hasFilters = !!(filters.q || filters.status || filters.categoryId || filters.from || filters.to || filters.needsReview)

  function clear() {
    setSearch('')
    setParams(new URLSearchParams(), { replace: true })
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Documentos</h1>
          <p>Pesquise pelo nome do arquivo ou pelo conteúdo extraído do PDF.</p>
        </div>
      </div>

      <div className="card">
        <div className="filters">
          <div className="field">
            <label>Buscar</label>
            <div className="search">
              <Search size={16} />
              <input type="search" placeholder="Nome ou texto do documento..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
          </div>
          <div className="field">
            <label>Categoria</label>
            <select value={filters.categoryId} onChange={(e) => update({ categoryId: e.target.value || undefined })}>
              <option value="">Todas</option>
              {categories.data?.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Status</label>
            <select value={filters.status} onChange={(e) => update({ status: e.target.value || undefined })}>
              <option value="">Todos</option>
              {(Object.keys(statusLabel) as DocumentStatus[]).map((s) => (
                <option key={s} value={s}>{statusLabel[s]}</option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>De</label>
            <input type="date" value={filters.from} onChange={(e) => update({ from: e.target.value || undefined })} />
          </div>
          <div className="field">
            <label>Até</label>
            <input type="date" value={filters.to} onChange={(e) => update({ to: e.target.value || undefined })} />
          </div>
          <div className="field">
            <label className="check">
              <input type="checkbox" checked={filters.needsReview} onChange={(e) => update({ needsReview: e.target.checked ? 'true' : undefined })} />
              Só para revisar
            </label>
            {hasFilters && (
              <button className="btn btn-ghost btn-sm" onClick={clear}>
                <X size={14} /> Limpar
              </button>
            )}
          </div>
        </div>

        {documents.isLoading && <Spinner />}
        {documents.isError && <div className="form-error">{errorMessage(documents.error)}</div>}
        {documents.data && (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Documento</th>
                    <th>Categoria</th>
                    <th>Status</th>
                    <th>Confiança</th>
                    <th>Tamanho</th>
                    <th>Processado em</th>
                  </tr>
                </thead>
                <tbody>
                  {documents.data.content.map((d) => (
                    <tr key={d.id} className="clickable" onClick={() => setSelected(d.id)}>
                      <td>
                        <div className="cell-main" title={d.fileName}>{d.fileName}</div>
                        <div className="cell-sub">
                          {d.pageCount} pág. · {d.ocrUsed ? 'OCR' : 'texto digital'}
                          {d.needsReview && <> · <span style={{ color: 'var(--warn)' }}>revisar</span></>}
                        </div>
                      </td>
                      <td><CategoryChip name={d.categoryName} color={d.categoryColor} /></td>
                      <td><StatusBadge status={d.status} /></td>
                      <td><Confidence value={d.confidence} /></td>
                      <td>{formatBytes(d.sizeBytes)}</td>
                      <td>{formatDateTime(d.processedAt)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {documents.data.content.length === 0 && (
                <div className="empty">{hasFilters ? 'Nenhum documento encontrado com esses filtros.' : 'Nenhum documento processado ainda.'}</div>
              )}
            </div>
            <Pagination
              page={documents.data.page}
              totalPages={documents.data.totalPages}
              totalElements={documents.data.totalElements}
              onChange={(p) => update({ page: p === 0 ? undefined : String(p) })}
            />
          </>
        )}
      </div>

      {selected !== null && <DocumentDrawer id={selected} onClose={() => setSelected(null)} />}
    </>
  )
}
