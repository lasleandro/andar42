import { readData, writeJson } from './api'

/** The office's AI assistants (roadmap MR5, after Kirya's AI clients screen): the policy, one row per assistant with
 * its people and setup values, the office's own Gemini Enterprise client, and how many MCP tools are on. */
export type AiPerson = { user_id: number; name: string; connected_at: string }
export type OfficeClient = { client_id: string; client_name: string; host: string; status: string; created_at: string | null; secret_rotated_at: string | null }
export type Assistant = {
  key: string; name: string; kind: 'platform' | 'office'; allowed: boolean; people: AiPerson[]
  open_url: string | null; office_clients?: OfficeClient[]
}
export type AiSetup = { mcp_url: string; authorization_url: string; token_url: string; scopes: string }
export type AiPolicy = { mode: 'off' | 'allowlist'; egress_acknowledged_at: string | null }
export type AiClientsScreen = { policy: AiPolicy; assistants: Assistant[]; setup: AiSetup; tools: { enabled: number; total: number } }

const key = (value: string) => encodeURIComponent(value)

export const getAiClients = () => readData<AiClientsScreen>('/api/v1/ai-clients')
export const setAiPolicy = (mode: AiPolicy['mode'], acknowledgeEgress: boolean) =>
  writeJson<AiClientsScreen>('/api/v1/ai-client-policy', 'PUT', { mode, acknowledge_egress: acknowledgeEgress })
export const setAssistantAllowed = (assistant: string, allowed: boolean, acknowledgeEgress: boolean) =>
  writeJson<AiClientsScreen>(`/api/v1/ai-clients/${key(assistant)}`, 'PUT', { allowed, acknowledge_egress: acknowledgeEgress })
export const disconnectPerson = (assistant: string, userId: number) =>
  writeJson<AiClientsScreen>(`/api/v1/ai-clients/${key(assistant)}/people/${userId}`, 'DELETE')
export const issueOfficeClient = (assistant: string) =>
  writeJson<OfficeClient & { client_secret: string }>(`/api/v1/ai-clients/${key(assistant)}/office-clients`, 'POST', { acknowledge_egress: true })
export const rotateOfficeClient = (clientId: string) =>
  writeJson<{ client_id: string; client_secret: string }>(`/api/v1/office-clients/${key(clientId)}/secret`, 'POST')
export const revokeOfficeClient = (clientId: string) => writeJson(`/api/v1/office-clients/${key(clientId)}`, 'DELETE')

/** The office's MCP tools (after Kirya's "Kirya MCP" tools tab): every tool of the registry, by family, with the
 * roles that may call it, and one switch for every assistant. */
export type McpTool = {
  name: string; family: string; description: string; action: string; roles: string[]; read_only: boolean; enabled: boolean
}
export const getMcpTools = () => readData<McpTool[]>('/api/v1/mcp-tools')
export const setMcpTool = (tool: string, enabled: boolean) =>
  writeJson<McpTool[]>(`/api/v1/mcp-tools/${key(tool)}`, 'PUT', { enabled })

/** A member's side: the assistants connected under their name, in every office, and what to paste in their own. */
export type ConnectedApp = { tenant_id: number; tenant: string; connection_id: string; client_name: string; connected_at: string }
export type ChatClient = { client_id: string | null; client_name: string; kind: 'platform' | 'office'; open_url: string | null }
export type ChatClients = { mcp_url: string; clients: ChatClient[] }

export const listConnectedApps = () => readData<ConnectedApp[]>('/api/v1/oauth/connected-apps')
export const revokeConnectedApp = (tenantId: number, connectionId: string) =>
  writeJson(`/api/v1/oauth/connected-apps/${tenantId}/${key(connectionId)}`, 'DELETE')
export const getChatClients = () => readData<ChatClients>('/api/v1/oauth/chat-clients')
