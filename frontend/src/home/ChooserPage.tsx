import { useEffect, useState } from 'react'
import { Building2, ChevronRight, Server, Settings, type LucideIcon } from 'lucide-react'
import type { StartArea } from '../auth/roles'
import { cn } from '../lib/utils'
import { useLocale } from '../localeContext'
import { message, type MessageKey } from '../messages'
import { getOfficeProjects, type OfficeProject } from '../services/panel'

type Choice = { href: StartArea; title: MessageKey; description: MessageKey; Icon: LucideIcon; tone: string }
const CHOICES: Choice[] = [
  { href: '/settings', title: 'admin.nav', description: 'home.choose.settings', Icon: Settings, tone: 'bg-mint-soft text-accent' },
  { href: '/office', title: 'panel.office.nav', description: 'home.choose.office', Icon: Building2, tone: 'bg-peach text-warning' },
  { href: '/platform/office', title: 'admin.platform.office.title', description: 'home.choose.platform', Icon: Server, tone: 'bg-sky text-accent-secondary' },
]
const CARD = 'group relative flex min-h-56 flex-col justify-between gap-6 rounded-panel border border-line bg-surface p-8 shadow-sm transition hover:-translate-y-0.5 hover:border-accent hover:shadow-md motion-reduce:transition-none motion-reduce:hover:translate-y-0'

/** The start of a person with more than one area: the office's settings, its work, what the platform does in it, each one
 * the person's roles open. With more than one project, the office's card lists them, each opening its own office. */
export default function ChooserPage({ office, areas }: { office: string; areas: StartArea[] }) {
  const { locale } = useLocale()
  const [projects, setProjects] = useState<OfficeProject[]>([])
  useEffect(() => { getOfficeProjects().then(setProjects, () => setProjects([])) }, [])

  return <section className="flex flex-col gap-8">
    <div>
      <p className="text-sm font-bold text-accent">{office}</p>
      <h1 className="mt-1 text-4xl font-extrabold tracking-tight text-navy">{message(locale, 'home.choose.title')}</h1>
    </div>
    <div className={cn('grid gap-6 md:grid-cols-2', areas.length > 2 && 'xl:grid-cols-3')}>
      {CHOICES.filter(choice => areas.includes(choice.href)).map(({ href, title, description, Icon, tone }) => {
        const listed = href === '/office' && projects.length > 1
        return <div key={href} className={cn(CARD, 'has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-focus')}>
          <span aria-hidden="true" className={`flex size-16 items-center justify-center rounded-panel ${tone}`}><Icon size={32} /></span>
          <a href={href} className="block outline-none after:absolute after:inset-0 after:content-['']">
            <span className="block text-3xl font-extrabold text-navy group-hover:text-accent">{message(locale, title)}</span>
            <span className="mt-2 block text-ink-muted">{message(locale, description)}</span>
          </a>
          {listed && <ul aria-label={message(locale, 'home.choose.projects')} className="relative z-10 flex flex-col gap-1">
            {projects.map(project => <li key={project.id}>
              <a href={`/office?project=${project.id}`}
                className="flex items-center justify-between rounded-control border border-line px-3 py-2 font-bold text-navy outline-none hover:bg-mint-soft focus-visible:ring-2 focus-visible:ring-focus">
                {project.name}<ChevronRight size={16} aria-hidden="true" /></a>
            </li>)}
          </ul>}
        </div>
      })}
    </div>
  </section>
}
