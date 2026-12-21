export type Role = 'ADMIN' | 'OPERATOR' | 'VIEWER'
export type DocumentStatus = 'PROCESSED' | 'DUPLICATE' | 'QUARANTINE' | 'FAILED' | 'ARCHIVED'
export type AlertLevel = 'INFO' | 'WARNING' | 'ERROR'

export interface User {
  id: number
  username: string
  fullName: string
  role: Role
}

export interface LoginResponse {
  token: string
  expiresAt: string
  user: User
}

export interface DocumentItem {
  id: number
  fileName: string
  originalName: string
  categoryId: number
  categoryName: string
  categoryColor: string
  categoryRestricted: boolean
  status: DocumentStatus
  sizeBytes: number
  pageCount: number
  ocrUsed: boolean
  confidence: number
  matchedKeywords?: string | null
  needsReview: boolean
  note?: string | null
  reclassifiedBy?: string | null
  processedAt: string
  textExcerpt?: string | null
  extractedFields?: string | null
}

export interface Page<T> {
  content: T[]
  page: number
  size: number
  totalElements: number
  totalPages: number
}

export interface DocumentFilters {
  q?: string
  status?: DocumentStatus | ''
  categoryId?: number | ''
  from?: string
  to?: string
  needsReview?: boolean
  page: number
  size: number
}

export interface Category {
  id: number
  name: string
  description?: string | null
  color: string
  priority: number
  restricted: boolean
  systemCategory: boolean
  keywords: string[]
}

export interface CategoryInput {
  name: string
  description: string
  color: string
  priority: number
  restricted: boolean
  keywords: string[]
}

export interface EngineStatus {
  online: boolean
  lastHeartbeat?: string | null
  version?: string | null
  hostname?: string | null
  pendingQueue: number
  diskFreeGb?: number | null
  deadLetters?: number
  authFailing?: boolean
}

export type EngineCommand = 'RELOAD_CONFIG' | 'REPROCESS_QUARANTINE' | 'RESCAN_INPUT'

export interface Summary {
  totalProcessed: number
  todayProcessed: number
  failures: number
  duplicates: number
  needsReview: number
  unreadAlerts: number
  engine: EngineStatus
}

export interface TimelineEntry {
  date: string
  processed: number
  failures: number
  duplicates: number
}

export interface CategoryShare {
  name: string
  color: string
  total: number
}

export interface Settings {
  version: number
  inputDir: string
  storageDir: string
  archiveDir: string
  quarantineDir: string
  duplicatesDir: string
  reportsDir: string
  retentionDays: number
  cleanupHour: number
  reportHour: number
  diskAlertGb: number
  titleWords: number
  ocrLanguage: string
  ocrDpi: number
  ocrMaxPages: number
  minTextChars: number
  minFileBytes: number
  workers: number
  rescanMinutes: number
}

export interface AlertItem {
  id: number
  createdAt: string
  level: AlertLevel
  message: string
  read: boolean
}

export interface ManagedUser {
  id: number
  username: string
  fullName: string
  role: Role
  active: boolean
  createdAt: string
  lastLoginAt?: string | null
}

export interface ApiError {
  status: number
  error: string
  fields?: Record<string, string>
}

export interface AuditEvent {
  id: number
  occurredAt: string
  actor: string
  action: string
  targetType?: string | null
  targetId?: string | null
  details?: string | null
  ip?: string | null
  success: boolean
}
