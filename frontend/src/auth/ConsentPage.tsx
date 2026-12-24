import { Button } from '../components/ui/button'
import { NativeSelect } from '../components/ui/native-select'
import { useEffect, useState } from 'react'
import { ShieldCheck } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { readData, writeJson } from '../services/api'
import { getSession, SIGN_IN_URL } from '../services/session'
import { useTenants, useTenantSwitch } from './TenantSwitcher'

type ConsentRequest = { client_name: string; scopes: string[]; tenant: string; builder?: boolean; allowed: boolean }

/** The sign-in that comes back to this request (`return_to`, roadmap MR5): only this page's own address. */
export function signInHere(requestId: string): string {
  return `${SIGN_IN_URL}?${new URLSearchParams({ return_to: `/oauth/consent?request_id=${requestId}` })}`
}

/** Where a person allows the office's AI assistant to read their work (MCP), in the tenant they are signed in to. A
 * member of several offices picks one first (the session moves to it and the page reloads, on the same request). A
 * request of the template builder (roadmap BM1) is a platform operator's: it drafts templates and reads no office. */
export default function ConsentPage() {
  const { locale } = useLocale()
  const requestId = new URLSearchParams(window.location.search).get('request_id') ?? ''
  const tenants = useTenants()
  const { switching, switchTo } = useTenantSwitch()
  const [request, setRequest] = useState<ConsentRequest | 'signedOut' | 'missing' | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    void getSession().then(session => {
      if (!session) return setRequest('signedOut')
      readData<ConsentRequest>(`/api/v1/oauth/requests/${encodeURIComponent(requestId)}`).then(setRequest, () => setRequest('missing'))
    })
  }, [requestId])

  async function decide(approve: boolean) {
    const result = await writeJson<{ redirect_to: string }>(`/api/v1/oauth/requests/${encodeURIComponent(requestId)}/decision`, 'POST', { approve })
    if (result.ok) window.location.assign(result.data.redirect_to)
    else setFailed(true)
  }

  if (request === null) return null
  if (request === 'signedOut') return <section className="flex max-w-xl flex-col gap-4">
    <p className="text-ink">{message(locale, 'auth.consent.signIn')}</p>
    <a className="session-button is-primary self-start" href={signInHere(requestId)}>{message(locale, 'auth.signIn')}</a>
  </section>
  if (request === 'missing') return <p role="alert" className="text-ink-muted">{message(locale, 'auth.consent.missing')}</p>
  const builder = Boolean(request.builder)
  return <section className="flex max-w-xl flex-col gap-5 rounded-panel border border-line bg-surface p-6 shadow-sm">
    <h1 className="flex items-center gap-3 text-2xl font-extrabold tracking-tight text-ink">
      <span aria-hidden="true" className="flex size-10 items-center justify-center rounded-control bg-accent text-on-accent"><ShieldCheck size={20} /></span>
      {message(locale, builder ? 'auth.consent.builder.title' : 'auth.consent.title', { client: request.client_name })}
    </h1>
    <p className="text-ink">{builder ? message(locale, 'auth.consent.builder.who') : message(locale, 'auth.consent.tenant', { tenant: request.tenant })}</p>
    {!builder && tenants.length > 1 && <label className="flex flex-col gap-1 text-sm font-bold text-ink">
      {message(locale, 'auth.consent.pickTenant')}
      <NativeSelect value={String(tenants.find(t => t.current)?.id ?? '')} disabled={switching}
        onChange={event => void switchTo(Number(event.target.value))}>
        {tenants.map(tenant => <option key={tenant.id} value={tenant.id}>{tenant.display_name}</option>)}
      </NativeSelect>
    </label>}
    {builder ? <ul className="flex list-disc flex-col gap-1 pl-5 text-ink">
      <li>{message(locale, 'auth.consent.builder.drafts')}</li>
      <li>{message(locale, 'auth.consent.builder.noPublish')}</li>
      <li>{message(locale, 'auth.consent.builder.revoke')}</li>
    </ul> : <ul className="flex list-disc flex-col gap-1 pl-5 text-ink">
      <li>{message(locale, 'auth.consent.reads')}</li>
      <li>{message(locale, 'auth.consent.noDecisions')}</li>
      <li>{message(locale, 'auth.consent.revoke')}</li>
    </ul>}
    {!request.allowed && <p role="alert" className="text-danger">{message(locale, builder ? 'auth.consent.builder.notAllowed' : 'auth.consent.notAllowed')}</p>}
    {failed && <p role="alert" className="text-danger">{message(locale, 'auth.consent.failed')}</p>}
    <div className="flex flex-wrap gap-3">
      {request.allowed && <Button type="button" onClick={() => void decide(true)}>{message(locale, 'auth.consent.approve')}</Button>}
      <Button type="button" variant="outline" onClick={() => void decide(false)}>{message(locale, 'auth.consent.deny')}</Button>
    </div>
  </section>
}
