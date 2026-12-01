const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

let token = localStorage.getItem('fleet-token') || ''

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
  token = data.id_token
  localStorage.setItem('fleet-token', token)
  localStorage.setItem('fleet-email', data.email)
  return data.email
}

export function logout(): void {
  token = ''
  localStorage.removeItem('fleet-token')
  localStorage.removeItem('fleet-email')
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(API + path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  })
  if (!response.ok) {
    throw new Error(`${response.status}: ${await response.text()}`)
  }
  return response.json() as Promise<T>
}

export async function exportCsv(report: string): Promise<void> {
  const response = await fetch(`${API}/reports/export?report=${encodeURIComponent(report)}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!response.ok) throw new Error(`Экспорт недоступен: ${response.status}`)
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = `${report}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
