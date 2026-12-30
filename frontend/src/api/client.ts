import type { ContentList, ContentOverview, User } from '../types'

const TOKEN_KEY = 'new-media-automation-token'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = window.localStorage.getItem(TOKEN_KEY)
  const headers = new Headers(init?.headers)
  headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(path, { ...init, headers })
  if (!response.ok) {
    let message = '请求失败'
    try {
      const body = await response.json()
      message = body.detail || message
    } catch {
      // Keep the generic message when the server did not return JSON.
    }
    throw new ApiError(response.status, message)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  tokenKey: TOKEN_KEY,
  login(email: string, password: string) {
    return request<{ token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
  },
  me() {
    return request<User>('/api/auth/me')
  },
  logout() {
    return request<void>('/api/auth/logout', { method: 'POST' })
  },
  overview() {
    return request<ContentOverview>('/api/content/overview')
  },
  listContent() {
    return request<ContentList>('/api/content')
  },
}
