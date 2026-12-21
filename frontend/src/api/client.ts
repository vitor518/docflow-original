import axios, { AxiosError } from 'axios'
import type { ApiError } from './types'

const TOKEN_KEY = 'docflow.token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

let onUnauthorized: (() => void) | null = null
/** O AuthProvider registra aqui o que fazer quando o token expira ou é recusado. */
export function setUnauthorizedHandler(fn: (() => void) | null) {
  onUnauthorized = fn
}

export const api = axios.create({ baseURL: '/api', timeout: 30_000 })

api.interceptors.request.use((config) => {
  const token = tokenStore.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiError>) => {
    const isLogin = error.config?.url?.includes('/auth/login')
    if (error.response?.status === 401 && !isLogin) onUnauthorized?.()
    return Promise.reject(error)
  },
)

/** Converte qualquer erro em texto amigável para exibir ao usuário. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError<ApiError>(error)) {
    if (!error.response) return 'Não foi possível conectar ao servidor.'
    const data = error.response.data
    if (data?.fields) {
      const first = Object.values(data.fields)[0]
      if (first) return first
    }
    if (data?.error) return data.error
    return `Erro ${error.response.status}`
  }
  return error instanceof Error ? error.message : 'Erro inesperado'
}
