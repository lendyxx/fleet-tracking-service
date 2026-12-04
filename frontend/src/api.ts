const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

let token = localStorage.getItem('fleet-token') || ''
let refreshToken = localStorage.getItem('fleet-refresh') || ''

export function isAuthenticated(): boolean {
  return Boolean(token)
}

export function currentEmail(): string {
  return localStorage.getItem('fleet-email') || ''
}

export function currentRole(): string {
  if (!token) return ''
  try {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const payload = JSON.parse(atob(part + '='.repeat((4 - part.length % 4) % 4)))
    return payload.role || ''
  } catch {
    return ''
  }
}

function storeSession(idToken: string, newRefresh = refreshToken): void {
  token = idToken
  refreshToken = newRefresh
  localStorage.setItem('fleet-token', idToken)
  if (newRefresh) localStorage.setItem('fleet-refresh', newRefresh)
}

export async function login(email: string, password: string): Promise<string> {
  const response = await fetch(API + '/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Вход не удался: ${response.status}`)
  }
  const data = await response.json()
  storeSession(data.id_token, data.refresh_token)
  localStorage.setItem('fleet-email', data.email)
  return data.email
}

export function demoLogin(role: 'admin' | 'operator'): void {
  storeSession(role, '')
  localStorage.setItem('fleet-email', `demo-${role}@local`)
}

export async function refreshSession(): Promise<boolean> {
  if (!refreshToken) return false
  try {
    const response = await fetch(API + '/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })
    if (!response.ok) return false
    const data = await response.json()
    storeSession(data.id_token, data.refresh_token || refreshToken)
    return true
  } catch {
    return false
  }
}

export function logout(): void {
  token = ''
  refreshToken = ''
  localStorage.removeItem('fleet-token')
  localStorage.removeItem('fleet-refresh')
  localStorage.removeItem('fleet-email')
  window.dispatchEvent(new Event('fleet-logout'))
}

async function fetchWithAuth(path: string, options: RequestInit = {}): Promise<Response> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${token}`,
    ...(options.headers as Record<string, string> || {}),
  }
  let response = await fetch(API + path, { ...options, headers })
  if (response.status === 401 && await refreshSession()) {
    headers.Authorization = `Bearer ${token}`
    response = await fetch(API + path, { ...options, headers })
  }
  if (response.status === 401) {
    logout()
    throw new Error('Сессия истекла, войдите снова')
  }
  return response
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetchWithAuth(path, options)
  if (!response.ok) {
    throw new Error(`${response.status}: ${await response.text()}`)
  }
  return response.json() as Promise<T>
}

export async function exportCsv(report: string): Promise<void> {
  const response = await fetchWithAuth(`/reports/export?report=${encodeURIComponent(report)}`)
  if (!response.ok) throw new Error(`Экспорт недоступен: ${response.status}`)
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = `${report}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
