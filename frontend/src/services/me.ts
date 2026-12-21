import type { Avatar, AvatarPart } from '../avatars/sprites'
import { readData, writeJson } from './api'

/** The person's avatar, whether they chose it, and the lists each choice comes from (FC6b step 8). */
export type MyAvatar = { avatar: Avatar; chosen: boolean; options: Record<AvatarPart, string[]> }

export const getMyAvatar = () => readData<MyAvatar>('/api/v1/me/avatar')
export const saveMyAvatar = (avatar: Avatar) => writeJson<{ avatar: Avatar; chosen: boolean }>('/api/v1/me/avatar', 'PUT', avatar)
