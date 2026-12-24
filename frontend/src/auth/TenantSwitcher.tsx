import { Button } from '../components/ui/button'
import { useEffect, useState } from 'react'
import { Building2, ChevronDown, LayoutGrid, Settings } from 'lucide-react'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuRadioGroup, DropdownMenuRadioItem,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '../components/ui/dropdown-menu'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import { reloadPage, replacePage } from '../services/navigation'
import { followLink } from '../services/router'
import { listTenants, switchTenant, type TenantChoice } from '../services/session'
import { useToast } from '../ui/ToastContext'
import { configures } from './roles'

/** The offices of this person; empty until read, or when the list cannot be read. */
export function useTenants(): TenantChoice[] {
  const [tenants, setTenants] = useState<TenantChoice[]>([])
  useEffect(() => {
    let active = true
    void listTenants().then(result => { if (active) setTenants(result) })
    return () => { active = false }
  }, [])
  return tenants
}

/** Move the session to another office and reload the page, or open `landing` in its place; a toast when the switch
 * is refused. */
export function useTenantSwitch(): { switching: boolean; switchTo: (tenantId: number, landing?: string) => Promise<void> } {
  const toast = useToast()
  const [switching, setSwitching] = useState(false)

  async function switchTo(tenantId: number, landing?: string) {
    setSwitching(true)
    if (await switchTenant(tenantId)) {
      if (landing) replacePage(landing)
      else reloadPage()
      return
    }
    setSwitching(false)
    toast.error({ key: 'auth.tenant.switchFailed' })
  }

  return { switching, switchTo }
}

/** The office's menu, on its name in the header: the person's other offices, to switch to one (the page reloads), the
 * page with all of them (roadmap TS4) for those with several or who operate the platform, and the office's settings
 * for those who configure it. Only the name when there is none of these. */
export default function OfficeMenu({ currentName, roles, operator = false }: { currentName: string; roles: string[]; operator?: boolean }) {
  const { locale } = useLocale()
  const tenants = useTenants()
  const { switching, switchTo } = useTenantSwitch()
  const switches = tenants.length > 1
  const offices = switches || operator
  const settings = configures(roles)

  if (!offices && !settings) return <strong>{currentName}</strong>
  const current = tenants.find(tenant => tenant.current)
  return <DropdownMenu>
    <DropdownMenuTrigger disabled={switching}
      className="inline-flex max-w-[260px] items-center gap-1.5 rounded-full border border-accent bg-mint-soft px-2.5 py-1 text-xs font-bold text-ink outline-none hover:brightness-[.97] focus-visible:ring-2 focus-visible:ring-focus/30">
      <Building2 size={15} aria-hidden="true" className="flex-none text-accent" />
      <span className="truncate">{currentName}</span>
      <ChevronDown size={15} aria-hidden="true" className="flex-none text-accent" />
    </DropdownMenuTrigger>
    <DropdownMenuContent align="start" className="w-64">
      {switches && <>
        <DropdownMenuLabel>{message(locale, 'auth.tenant.switch')}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={String(current?.id ?? '')} onValueChange={value => void switchTo(Number(value))}>
          {tenants.map(tenant => <DropdownMenuRadioItem key={tenant.id} value={String(tenant.id)}>{tenant.display_name}</DropdownMenuRadioItem>)}
        </DropdownMenuRadioGroup>
      </>}
      {offices && <DropdownMenuItem asChild>
        <a href="/offices" onClick={followLink}><LayoutGrid size={16} aria-hidden="true" />{message(locale, 'offices.seeAll')}</a>
      </DropdownMenuItem>}
      {offices && settings && <DropdownMenuSeparator />}
      {settings && <DropdownMenuItem asChild>
        <a href="/settings"><Settings size={16} aria-hidden="true" />{message(locale, 'admin.nav')}</a>
      </DropdownMenuItem>}
    </DropdownMenuContent>
  </DropdownMenu>
}

/** The person's other offices, each a button that switches to it: shown where the current office has nothing. */
export function OtherOffices() {
  const { locale } = useLocale()
  const others = useTenants().filter(tenant => !tenant.current)
  const { switching, switchTo } = useTenantSwitch()

  if (others.length === 0) return null
  return <div className="mt-4 flex flex-wrap items-center gap-2">
    <span>{message(locale, 'auth.tenant.others')}</span>
    {others.map(tenant => <Button key={tenant.id} type="button" disabled={switching}
      onClick={() => void switchTo(tenant.id)}>
      <Building2 size={15} aria-hidden="true" />{message(locale, 'auth.tenant.goTo', { office: tenant.display_name })}
    </Button>)}
  </div>
}
