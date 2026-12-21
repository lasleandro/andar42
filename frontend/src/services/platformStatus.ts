import { apiFetch } from './api'

export type PlatformStatus = { status: 'ready' } | { status: 'unavailable'; reason?: string }

/** Readiness of the platform. Anything other than a ready answer, a failed request included, is "unavailable". */
export async function getPlatformStatus(): Promise<PlatformStatus> {
  try {
    const response = await apiFetch('/health/ready')
    const body = await response.json() as { status?: unknown; reason?: unknown } | null
    if (response.ok && body?.status === 'ready') return { status: 'ready' }
    return { status: 'unavailable', reason: typeof body?.reason === 'string' ? body.reason : undefined }
  } catch {
    // No answer, or one that is not JSON (the API is down or unreachable): shown as unavailable, without a reason.
    return { status: 'unavailable' }
  }
}
