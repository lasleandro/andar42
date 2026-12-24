import type { Avatar } from '../avatars/sprites'
import { apiFetch, readData } from './api'

export type Session = {
  user: { id: number; email: string; avatar?: Avatar; platform_operator?: boolean }
  tenant: { id: number; display_name: string }
  roles: string[]
}

export const SIGN_IN_URL = '/api/v1/auth/google/start'

async function readSession(): Promise<Response> {
  return apiFetch('/api/v1/auth/session')
}

/** The signed-in session, or null when there is none. An expired access token is renewed once from the refresh cookie. */
export async function getSession(): Promise<Session | null> {
  try {
    let response = await readSession()
    if (response.status === 401) {
      const renewed = await apiFetch('/api/v1/auth/refresh', { method: 'POST' })
      if (!renewed.ok) return null
      response = await readSession()
    }
    return response.ok ? await response.json() as Session : null
  } catch {
    return null
  }
}

/** End the session on the server, which ends every token issued before. */
export async function signOut(): Promise<boolean> {
  try {
    return (await apiFetch('/api/v1/auth/logout', { method: 'POST' })).ok
  } catch {
    return false
  }
}

/** An office of this person, with their roles in it (roadmap TS0) and whether it is the platform's sandbox (PH4). */
export type TenantChoice = { id: number; display_name: string; current: boolean; roles: string[]; sandbox: boolean }

/** The offices this person can work in; fails when the list cannot be read (the Escritórios page says so). */
export const readTenants = () => readData<TenantChoice[]>('/api/v1/auth/tenants')

/** The offices this person can work in. Empty when the list cannot be read. */
export async function listTenants(): Promise<TenantChoice[]> {
  try {
    const response = await apiFetch('/api/v1/auth/tenants')
    if (!response.ok) return []
    const body = await response.json() as { data?: unknown }
    return Array.isArray(body.data) ? body.data as TenantChoice[] : []
  } catch {
    return []
  }
}

/** Move the session to another office of this person. */
export async function switchTenant(tenantId: number): Promise<boolean> {
  try {
    const response = await apiFetch('/api/v1/auth/tenant', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tenant_id: tenantId }),
    })
    return response.ok
  } catch {
    return false
  }
}

/** Whether the development administrator of `.env` can sign in on this server. */
export async function localSignInAvailable(): Promise<boolean> {
  try {
    return (await apiFetch('/api/v1/auth/local')).ok
  } catch {
    return false
  }
}

/** Sign in as the development administrator. */
export async function localSignIn(email: string, password: string): Promise<boolean> {
  try {
    const response = await apiFetch('/api/v1/auth/local', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }),
    })
    return response.ok
  } catch {
    return false
  }
}
