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

/** An AI assistant the platform knows (roadmap CA): its uses are its scopes, its reach counted, never listed. */
export type AiScope = 'andar42:read' | 'andar42:build'
export type PlatformAiClient = {
  client_id: string; name: string; status: 'active' | 'disabled'; scopes: AiScope[]; redirect_uris: string[]
  reach: { offices: number; connections: number }; created_at: string
}
export type PlatformAiSetup = { mcp_url: string; builder_url: string | null; authorization_url: string; token_url: string }
export type PlatformAiClients = { assistants: PlatformAiClient[]; setup: PlatformAiSetup }
/** A change of an assistant's return addresses, shown to every operator for a few days. */
export type AiClientNotice = { id: number; client_id: string; name: string; added: string[]; removed: string[]; actor_email: string | null; created_at: string }

const aiClient = (clientId: string) => `/api/v1/platform/ai-clients/${encodeURIComponent(clientId)}`
export const listPlatformAiClients = () => readData<PlatformAiClients>('/api/v1/platform/ai-clients')
export const listAiClientNotices = () => readData<AiClientNotice[]>('/api/v1/platform/ai-clients/notices')
export const registerPlatformAiClient = (body: { client_id: string; name: string; redirect_uris: string[]; scopes: AiScope[] }) =>
  writeJson<PlatformAiClient>('/api/v1/platform/ai-clients', 'POST', body)
export const changePlatformAiClient = (clientId: string, body: { name: string; scopes: AiScope[]; confirm_name?: string }) =>
  writeJson<PlatformAiClient>(aiClient(clientId), 'PUT', body)
export const setAiClientRedirects = (clientId: string, redirectUris: string[], confirmName: string) =>
  writeJson<PlatformAiClient>(`${aiClient(clientId)}/redirect-uris`, 'PUT', { redirect_uris: redirectUris, confirm_name: confirmName })
export const setAiClientStatus = (clientId: string, status: 'active' | 'disabled', confirmName?: string) =>
  writeJson<PlatformAiClient>(`${aiClient(clientId)}/status`, 'PUT', { status, ...(confirmName ? { confirm_name: confirmName } : {}) })
