import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Download, X } from 'lucide-react'
import { fetchCategories, fetchDocument, fetchDocumentFile, reclassifyDocument } from '../api/endpoints'
import { errorMessage } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { formatBytes, formatDateTime, formatIsoDate, formatMoney, parseFields } from '../lib/format'
import { useToast } from './Toast'
import { CategoryChip, Confidence, Spinner, StatusBadge } from './ui'

export function DocumentDrawer({ id, onClose }: { id: number; onClose: () => void }) {
  const { hasRole } = useAuth()
  const toast = useToast()
  const queryClient = useQueryClient()
  const [pdfUrl, setPdfUrl] = useState<string | null>(null)
  const [pdfError, setPdfError] = useState('')
  const [target, setTarget] = useState<number | ''>('')

  const doc = useQuery({ queryKey: ['document', id], queryFn: () => fetchDocument(id) })
  const categories = useQuery({ queryKey: ['categories'], queryFn: fetchCategories, enabled: hasRole('ADMIN', 'OPERATOR') })

  useEffect(() => {
    let url: string | undefined
    let cancelled = false
    setPdfUrl(null)
    setPdfError('')
    fetchDocumentFile(id)
      .then((blob) => {
        if (cancelled) return
        url = URL.createObjectURL(blob)
        setPdfUrl(url)
      })
      .catch(() => !cancelled && setPdfError('O arquivo não está disponível no armazenamento.'))
    return () => {
      cancelled = true
      if (url) URL.revokeObjectURL(url)
    }
  }, [id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const reclassify = useMutation({
    mutationFn: (categoryId: number) => reclassifyDocument(id, categoryId),
    onSuccess: () => {
      toast.success('Documento reclassificado.')
      setTarget('')
      queryClient.invalidateQueries({ queryKey: ['document', id] })
      queryClient.invalidateQueries({ queryKey: ['documents'] })
      queryClient.invalidateQueries({ queryKey: ['summary'] })
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  const d = doc.data
  const fields = parseFields(d?.extractedFields)

  return (
    <div className="drawer-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <aside className="drawer" role="dialog" aria-label="Detalhes do documento">
        <div className="drawer-head">
          <div style={{ minWidth: 0 }}>
            <h2 style={{ wordBreak: 'break-all' }}>{d?.fileName ?? 'Documento'}</h2>
            {d && (
              <div className="flex" style={{ marginTop: 8, flexWrap: 'wrap' }}>
                <StatusBadge status={d.status} />
                <CategoryChip name={d.categoryName} color={d.categoryColor} />
                {d.needsReview && <span className="badge badge-warn">Precisa de revisão</span>}
              </div>
            )}
          </div>
          <button className="btn btn-ghost btn-icon" onClick={onClose} aria-label="Fechar">
            <X size={16} />
          </button>
        </div>

        <div className="drawer-body">
          {doc.isLoading && <Spinner />}
          {doc.isError && <div className="form-error">{errorMessage(doc.error)}</div>}
          {d && (
            <>
              <div>
                {pdfError && <div className="form-error">{pdfError}</div>}
                {!pdfError && !pdfUrl && <Spinner />}
                {pdfUrl && <iframe className="preview" src={pdfUrl} title="Pré-visualização do PDF" />}
                {pdfUrl && (
                  <div className="row-actions">
                    <a className="btn btn-ghost btn-sm" href={pdfUrl} download={d.fileName}>
                      <Download size={14} /> Baixar PDF
                    </a>
                  </div>
                )}
              </div>

              {hasRole('ADMIN', 'OPERATOR') && (
                <div className="card" style={{ padding: 14 }}>
                  <div className="section-title">Reclassificar</div>
                  <div className="flex">
                    <select value={target} onChange={(e) => setTarget(e.target.value ? Number(e.target.value) : '')}>
                      <option value="">Escolha a categoria correta...</option>
                      {categories.data?.filter((c) => c.id !== d.categoryId).map((c) => (
                        <option key={c.id} value={c.id}>{c.name}</option>
                      ))}
                    </select>
                    <button className="btn" disabled={target === '' || reclassify.isPending} onClick={() => target !== '' && reclassify.mutate(target)}>
                      Aplicar
                    </button>
                  </div>
                  {d.reclassifiedBy && <div className="cell-sub" style={{ marginTop: 8 }}>Última reclassificação por {d.reclassifiedBy}.</div>}
                </div>
              )}

              <dl className="kv">
                <dt>Arquivo original</dt><dd>{d.originalName}</dd>
                <dt>Processado em</dt><dd>{formatDateTime(d.processedAt)}</dd>
                <dt>Tamanho</dt><dd>{formatBytes(d.sizeBytes)} · {d.pageCount} página(s)</dd>
                <dt>Extração</dt><dd>{d.ocrUsed ? 'OCR (documento escaneado)' : 'Texto digital'}</dd>
                <dt>Confiança</dt><dd><Confidence value={d.confidence} /></dd>
                <dt>Palavras-chave</dt><dd>{d.matchedKeywords || '—'}</dd>
                {d.note && (<><dt>Observação</dt><dd>{d.note}</dd></>)}
                {fields.cnpj && (<><dt>CNPJ</dt><dd>{fields.cnpj.join(', ')}</dd></>)}
                {fields.numero_nota && (<><dt>Nº da nota</dt><dd>{fields.numero_nota}</dd></>)}
                {fields.valor_total && (<><dt>Valor total</dt><dd>{formatMoney(fields.valor_total)}</dd></>)}
                {fields.datas && (<><dt>Datas</dt><dd>{fields.datas.map(formatIsoDate).join(', ')}</dd></>)}
              </dl>

              {d.textExcerpt && (
                <div>
                  <div className="section-title">Trecho do texto extraído</div>
                  <div className="excerpt">{d.textExcerpt}</div>
                </div>
              )}
            </>
          )}
        </div>
      </aside>
    </div>
  )
}
