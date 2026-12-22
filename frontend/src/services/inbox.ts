import type { Avatar } from '../avatars/sprites'
import { apiFetch, writeJson } from './api'

/** A member as a message names them: their current name and face. */
export type MessagePerson = { user_id: number; name: string | null; avatar: Avatar | null }
/** A message left in the office room (roadmap EN1): for a person, or for an agent's desk and the people of its station. */
export type InboxMessage = {
  id: number; project: { id: number; name: string }; sender: MessagePerson
  to: ({ kind: 'person' } & MessagePerson) | { kind: 'desk'; desk: string; agent_name: string | null }
  body: string; created_at: string; read_at: string | null
}
export type InboxPage = { data: InboxMessage[]; next_cursor: number | null; unread: number }
export type MessageTo = { user_id: number } | { desk: string }

/** The maximum length of a message, as the API keeps it. */
export const MAX_MESSAGE = 1000

export async function getInbox(): Promise<InboxPage> {
  const response = await apiFetch('/api/v1/messages?limit=50')
  if (!response.ok) throw new Error(`GET /api/v1/messages answered ${response.status}`)
  const page = await response.json() as InboxPage
  if (!Array.isArray(page.data)) throw new Error('GET /api/v1/messages answered without messages')
  return page
}
export const sendMessage = (projectId: number, to: MessageTo, body: string, key: string) =>
  writeJson<InboxMessage>(`/api/v1/office/${projectId}/messages`, 'POST', { to, body }, key)
export const markMessageRead = (messageId: number) => writeJson(`/api/v1/messages/${messageId}/read`, 'POST')
