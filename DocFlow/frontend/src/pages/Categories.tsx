import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Lock, Pencil, Plus, Trash2 } from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { errorMessage } from '../api/client'
import { createCategory, deleteCategory, fetchCategories, updateCategory } from '../api/endpoints'
import type { Category, CategoryInput } from '../api/types'
import { KeywordInput } from '../components/KeywordInput'
import { Modal } from '../components/Modal'
import { useToast } from '../components/Toast'
import { CategoryChip, Field, Spinner } from '../components/ui'

const EMPTY: CategoryInput = { name: '', description: '', color: '#7C3AED', priority: 100, restricted: false, keywords: [] }

function CategoryForm({ category, onClose }: { category: Category | null; onClose: () => void }) {
  const toast = useToast()
  const queryClient = useQueryClient()
  const [form, setForm] = useState<CategoryInput>(
    category
      ? {
          name: category.name,
          description: category.description ?? '',
          color: category.color,
          priority: category.priority,
          restricted: category.restricted,
          keywords: category.keywords,
        }
      : EMPTY,
  )
  const [error, setError] = useState('')

  const save = useMutation({
    mutationFn: () => (category ? updateCategory(category.id, form) : createCategory(form)),
    onSuccess: () => {
      toast.success('Categoria salva. O motor aplicará as mudanças em até 1 minuto.')
      queryClient.invalidateQueries({ queryKey: ['categories'] })
      onClose()
    },
    onError: (e) => setError(errorMessage(e)),
  })

  const set = <K extends keyof CategoryInput>(key: K, value: CategoryInput[K]) => setForm((f) => ({ ...f, [key]: value }))

  return (
    <Modal
      title={category ? `Editar ${category.name}` : 'Nova categoria'}
      onClose={onClose}
      wide
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose}>Cancelar</button>
          <button className="btn" disabled={save.isPending || !form.name.trim()} onClick={() => { setError(''); save.mutate() }}>
            Salvar
          </button>
        </>
      }
    >
      {error && <div className="form-error">{error}</div>}
      <div className="form-grid">
        <Field label="Nome" hint="Letras, números e _ (sem espaços). Ex.: JURIDICO">
          <input type="text" value={form.name} onChange={(e) => set('name', e.target.value.toUpperCase())} />
        </Field>
        <Field label="Prioridade" hint="Menor número vence em caso de empate.">
          <input type="number" min={1} max={9000} value={form.priority} onChange={(e) => set('priority', Number(e.target.value))} />
        </Field>
      </div>
      <Field label="Descrição">
        <input type="text" value={form.description} onChange={(e) => set('description', e.target.value)} />
      </Field>
      <div className="flex" style={{ gap: 24, marginBottom: 14 }}>
        <div className="field" style={{ margin: 0 }}>
          <label>Cor</label>
          <input type="color" value={form.color} onChange={(e) => set('color', e.target.value)} />
        </div>
        <label className="check">
          <input type="checkbox" checked={form.restricted} onChange={(e) => set('restricted', e.target.checked)} />
          <span>
            <strong>Acesso restrito</strong>
            <br />
            <small className="muted">Leitores não veem nem baixam (use para dados pessoais — LGPD).</small>
          </span>
        </label>
      </div>
      <Field label="Palavras-chave" hint="Frases com mais palavras valem mais pontos. Acentos e maiúsculas são ignorados; a palavra precisa aparecer inteira.">
        <KeywordInput value={form.keywords} onChange={(k) => set('keywords', k)} />
      </Field>
    </Modal>
  )
}

export function Categories() {
  const { hasRole } = useAuth()
  const toast = useToast()
  const queryClient = useQueryClient()
  const isAdmin = hasRole('ADMIN')
  const [editing, setEditing] = useState<Category | 'new' | null>(null)

  const { data, isLoading, isError, error } = useQuery({ queryKey: ['categories'], queryFn: fetchCategories })

  const remove = useMutation({
    mutationFn: (id: number) => deleteCategory(id),
    onSuccess: () => {
      toast.success('Categoria removida. Seus documentos foram movidos para GERAL e marcados para revisão.')
      queryClient.invalidateQueries({ queryKey: ['categories'] })
      queryClient.invalidateQueries({ queryKey: ['documents'] })
    },
    onError: (e) => toast.error(errorMessage(e)),
  })

  function confirmRemove(c: Category) {
    if (window.confirm(`Remover a categoria ${c.name}?\n\nOs documentos dela serão movidos para GERAL e marcados para revisão.`)) {
      remove.mutate(c.id)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Categorias</h1>
          <p>Regras que o motor usa para classificar cada documento pelo conteúdo.</p>
        </div>
        {isAdmin && (
          <button className="btn btn-accent" onClick={() => setEditing('new')}>
            <Plus size={16} /> Nova categoria
          </button>
        )}
      </div>

      <div className="card">
        {isLoading && <Spinner />}
        {isError && <div className="form-error">{errorMessage(error)}</div>}
        {data && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Categoria</th>
                  <th>Prioridade</th>
                  <th>Palavras-chave</th>
                  {isAdmin && <th />}
                </tr>
              </thead>
              <tbody>
                {data.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div className="flex">
                        <CategoryChip name={c.name} color={c.color} />
                        {c.restricted && <span className="badge badge-warn" title="Acesso restrito"><Lock size={12} /> restrita</span>}
                      </div>
                      <div className="cell-sub">{c.description}</div>
                    </td>
                    <td>{c.systemCategory ? '—' : c.priority}</td>
                    <td style={{ maxWidth: 480 }}>
                      {c.systemCategory ? (
                        <span className="muted">Categoria padrão para documentos sem correspondência.</span>
                      ) : c.keywords.length === 0 ? (
                        <span className="muted">Nenhuma — esta categoria nunca será atribuída.</span>
                      ) : (
                        <>
                          {c.keywords.slice(0, 8).map((k) => <span className="kw" key={k}>{k}</span>)}
                          {c.keywords.length > 8 && <span className="muted"> +{c.keywords.length - 8}</span>}
                        </>
                      )}
                    </td>
                    {isAdmin && (
                      <td style={{ whiteSpace: 'nowrap', textAlign: 'right' }}>
                        {!c.systemCategory && (
                          <>
                            <button className="btn btn-ghost btn-sm" onClick={() => setEditing(c)}>
                              <Pencil size={14} /> Editar
                            </button>{' '}
                            <button className="btn btn-ghost btn-sm" onClick={() => confirmRemove(c)} aria-label={`Remover ${c.name}`}>
                              <Trash2 size={14} color="#dc2626" />
                            </button>
                          </>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editing && <CategoryForm category={editing === 'new' ? null : editing} onClose={() => setEditing(null)} />}
    </>
  )
}
