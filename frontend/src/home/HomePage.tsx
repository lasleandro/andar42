import { Building2 } from 'lucide-react'
import { useLocale } from '../localeContext'
import { message } from '../messages'
import LocalSignInCard from '../auth/LocalSignInCard'
import SignInNotice from '../auth/SignInNotice'
import PlatformStatusCard from './PlatformStatusCard'

export default function HomePage() {
  const { locale } = useLocale()

  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <SignInNotice />
      <section className="relative overflow-hidden rounded-panel border border-line bg-surface p-8 shadow-sm sm:p-12">
        <span aria-hidden="true" className="absolute -top-16 -right-10 size-56 rounded-full bg-peach" />
        <span aria-hidden="true" className="absolute -right-6 bottom-6 size-24 rounded-full bg-mint" />
        <span aria-hidden="true" className="absolute top-10 right-44 size-10 rounded-full bg-sky" />
        <div className="relative">
          <span aria-hidden="true" className="flex size-14 items-center justify-center rounded-control bg-accent text-on-accent">
            <Building2 size={28} />
          </span>
          <h1 className="mt-6 text-5xl font-extrabold tracking-tight text-ink">{message(locale, 'shared.product.name')}</h1>
          <p className="mt-3 max-w-md text-lg text-ink-muted">{message(locale, 'home.tagline')}</p>
        </div>
      </section>
      <LocalSignInCard />
      <PlatformStatusCard />
    </div>
  )
}
