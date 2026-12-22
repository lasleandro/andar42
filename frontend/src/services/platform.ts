import { readData, writeJson } from './api'

/** A tenant as the platform console shows it (FC7 step 0): what identifies it, never its data. */
export type PlatformTenant = { id: number; key: string; name: string; status: 'active' | 'suspended' | 'retired'; domain: string | null; created_at: string }
export type PlatformEvent = {
  id: number; action: string; actor_email: string | null; tenant: string | null; details: Record<string, unknown>
  client_address: string | null; created_at: string
}
export type TenantInput = { key: string; name: string; domain: string; admin_email: string }

export const listPlatformTenants = () => readData<PlatformTenant[]>('/api/v1/platform/tenants')
export const listPlatformEvents = () => readData<PlatformEvent[]>('/api/v1/platform/events')
export const createPlatformTenant = (body: TenantInput) => writeJson<PlatformTenant>('/api/v1/platform/tenants', 'POST', body)
export const setTenantStatus = (tenantId: number, status: 'active' | 'suspended') =>
  writeJson<PlatformTenant>(`/api/v1/platform/tenants/${tenantId}/status`, 'PUT', { status })

/** A person holding the platform role (roadmap TP2). */
export type PlatformOperator = { user_id: number; email: string }
export const listPlatformOperators = () => readData<PlatformOperator[]>('/api/v1/platform/operators')
export const grantPlatformOperator = (email: string) => writeJson<PlatformOperator>('/api/v1/platform/operators', 'PUT', { email })
export const removePlatformOperator = (userId: number) => writeJson(`/api/v1/platform/operators/${userId}`, 'DELETE')
