import { useState } from 'react'
import { BarChart3, Bot, LayoutGrid, LogIn, LogOut, Menu, Server } from 'lucide-react'
import { AvatarHead } from '../avatars/AvatarHead'
import { Button } from '../components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuRadioGroup, DropdownMenuRadioItem,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '../components/ui/dropdown-menu'
import LanguageSwitcher from '../LanguageSwitcher'
import { useLocale, type Locale } from '../localeContext'
import { message } from '../messages'
import { followLink } from '../services/router'
import { signOut, SIGN_IN_URL } from '../services/session'
import { useToast } from '../ui/ToastContext'
import ConnectedAppsDialog from './ConnectedAppsDialog'
import { seesWork } from './roles'
import { useSession } from './SessionContext'

/** The header's right side. Signed in: one menu with the person (to their avatar), the offices and the platform's
 * settings for Kognita's operators (roadmap PH1), the assistants connected under their name, the language and sign-out.
 * Signed out: the language and the way in. Only the language while the session loads. */
export default function SessionMenu() {
  const { locale, setLocale } = useLocale()
  const toast = useToast()
  const { session, setSession } = useSession()
  const [connected, setConnected] = useState(false)

  async function handleSignOut() {
    if (await signOut()) setSession(null)
    else toast.error({ key: 'auth.signOutFailed' })
  }

  if (!session) {
    return <div className="flex items-center gap-3">
      <LanguageSwitcher />
      {session === null && <Button asChild><a href={SIGN_IN_URL}><LogIn size={16} aria-hidden="true" />{message(locale, 'auth.signIn')}</a></Button>}
    </div>
  }
  const email = session.user.email
  return <>{connected && <ConnectedAppsDialog onClose={() => setConnected(false)} />}<DropdownMenu>
    <DropdownMenuTrigger asChild>
      <Button variant="outline" size="icon" aria-label={message(locale, 'auth.menu.label')} title={message(locale, 'auth.menu.label')}>
        <Menu size={18} aria-hidden="true" />
      </Button>
    </DropdownMenuTrigger>
    <DropdownMenuContent align="end" className="w-64">
      <DropdownMenuItem asChild>
        <a href="/avatar" className="py-2">
          {session.user.avatar
            ? <AvatarHead avatar={session.user.avatar} size={36} />
            : <span aria-hidden="true" className="flex size-9 flex-none items-center justify-center rounded-full bg-peach text-sm font-extrabold text-warning">
              {email.slice(0, 1).toUpperCase()}</span>}
          <span className="flex min-w-0 flex-col">
            <span className="truncate font-semibold text-navy">{email}</span>
            <span className="text-xs text-ink-muted">{message(locale, 'avatar.title')}</span>
          </span>
        </a>
      </DropdownMenuItem>
      {seesWork(session.roles) && <DropdownMenuItem asChild>
        <a href="/indicators?tab=mine"><BarChart3 size={16} aria-hidden="true" />{message(locale, 'reports.tab.mine')}</a>
      </DropdownMenuItem>}
      <DropdownMenuItem onSelect={() => setConnected(true)}>
        <Bot size={16} aria-hidden="true" />{message(locale, 'auth.connected.title')}
      </DropdownMenuItem>
      {session.user.platform_operator && <>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <a href="/offices" onClick={followLink}><LayoutGrid size={16} aria-hidden="true" />{message(locale, 'offices.nav')}</a>
        </DropdownMenuItem>
        <DropdownMenuItem asChild>
          <a href="/platform"><Server size={16} aria-hidden="true" />{message(locale, 'admin.platform.nav')}</a>
        </DropdownMenuItem>
      </>}
      <DropdownMenuSeparator />
      <DropdownMenuLabel>{message(locale, 'shared.language.group')}</DropdownMenuLabel>
      <DropdownMenuRadioGroup value={locale} onValueChange={value => setLocale(value as Locale)}>
        <DropdownMenuRadioItem value="pt-BR">{message(locale, 'shared.language.portuguese')}</DropdownMenuRadioItem>
        <DropdownMenuRadioItem value="en-US">{message(locale, 'shared.language.english')}</DropdownMenuRadioItem>
      </DropdownMenuRadioGroup>
      <DropdownMenuSeparator />
      <DropdownMenuItem onSelect={() => void handleSignOut()}>
        <LogOut size={16} aria-hidden="true" />{message(locale, 'auth.signOut')}
      </DropdownMenuItem>
    </DropdownMenuContent>
  </DropdownMenu></>
}
