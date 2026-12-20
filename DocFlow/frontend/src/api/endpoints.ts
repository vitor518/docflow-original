import { api } from './client'
import type {
  AlertItem, AuditEvent, Category, CategoryInput, CategoryShare, DocumentFilters, DocumentItem, EngineCommand, EngineStatus,
  LoginResponse, ManagedUser, Page, Role, Settings, Summary, TimelineEntry, User,
} from './types'

// ── auth ─────────────────────────────────────────────────────────────────────
export const login = (username: string, password: string) =>
  api.post<LoginResponse>('/auth/login', { username, password }).then((r) => r.data)
export const fetchMe = () => api.get<User>('/auth/me').then((r) => r.data)
export const changePassword = (currentPassword: string, newPassword: string) =>
  api.put('/auth/password', { currentPassword, newPassword })

// ── documentos ───────────────────────────────────────────────────────────────
export const fetchDocuments = (f: DocumentFilters) =>
  api
    .get<Page<DocumentItem>>('/documents', {
      params: {
        q: f.q || undefined,
        status: f.status || undefined,
        categoryId: f.categoryId || undefined,
        from: f.from || undefined,
        to: f.to || undefined,
        needsReview: f.needsReview ? true : undefined,
        page: f.page,
        size: f.size,
        sort: 'processedAt,desc',
      },
    })
    .then((r) => r.data)
export const fetchDocument = (id: number) => api.get<DocumentItem>(`/documents/${id}`).then((r) => r.data)
export const fetchDocumentFile = (id: number) =>
  api.get<Blob>(`/documents/${id}/file`, { responseType: 'blob' }).then((r) => r.data)
export const reclassifyDocument = (id: number, categoryId: number) =>
  api.patch<DocumentItem>(`/documents/${id}/category`, { categoryId }).then((r) => r.data)

// ── categorias ───────────────────────────────────────────────────────────────
export const fetchCategories = () => api.get<Category[]>('/categories').then((r) => r.data)
export const createCategory = (c: CategoryInput) => api.post<Category>('/categories', c).then((r) => r.data)
export const updateCategory = (id: number, c: CategoryInput) =>
  api.put<Category>(`/categories/${id}`, c).then((r) => r.data)
export const deleteCategory = (id: number) => api.delete(`/categories/${id}`)

// ── dashboard / motor / alertas ──────────────────────────────────────────────
export const fetchSummary = () => api.get<Summary>('/dashboard/summary').then((r) => r.data)
export const fetchTimeline = (days: number) =>
  api.get<TimelineEntry[]>('/dashboard/timeline', { params: { days } }).then((r) => r.data)
export const fetchByCategory = () => api.get<CategoryShare[]>('/dashboard/by-category').then((r) => r.data)
export const fetchEngineStatus = () => api.get<EngineStatus>('/engine/status').then((r) => r.data)
export const sendEngineCommand = (type: EngineCommand) => api.post('/engine/commands', { type })
export const fetchAlerts = () => api.get<AlertItem[]>('/alerts').then((r) => r.data)
export const markAlertsRead = () => api.post('/alerts/read-all')

// ── configurações / usuários (ADMIN) ─────────────────────────────────────────
export const fetchSettings = () => api.get<Settings>('/settings').then((r) => r.data)
export const saveSettings = (s: Settings) => api.put<Settings>('/settings', s).then((r) => r.data)
export const fetchUsers = () => api.get<ManagedUser[]>('/users').then((r) => r.data)
export const createUser = (u: { username: string; fullName: string; password: string; role: Role }) =>
  api.post<ManagedUser>('/users', u).then((r) => r.data)
export const updateUser = (id: number, u: { fullName: string; role: Role; active: boolean }) =>
  api.put<ManagedUser>(`/users/${id}`, u).then((r) => r.data)
export const resetUserPassword = (id: number, newPassword: string) =>
  api.put(`/users/${id}/password`, { newPassword })
export const fetchAudit = (p: { actor?: string; action?: string; page: number; size?: number }) =>
  api
    .get<Page<AuditEvent>>('/audit', {
      params: { actor: p.actor || undefined, action: p.action || undefined, page: p.page, size: p.size ?? 50 },
    })
    .then((r) => r.data)
