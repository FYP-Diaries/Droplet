// Frame for the login, sign-up and reset screens (UI direction v2, Fayzan item 3).
// The window splits about 45 / 55: a deep pine brand panel on the left and the
// form card on the right. On a phone the brand panel shrinks to a strip at the top.
// The panel's words change with the screen, so the pages only pass their card.
import { Link, useLocation } from 'react-router-dom'
import { Wordmark } from '@/components/brand/DropletMark'
import usePageTitle from '@/lib/usePageTitle'

const BRAND = {
  '/login': { heading: 'Welcome back', tab: 'Log in' },
  '/signup': { heading: 'Start automating in minutes', tab: 'Sign up' },
  '/reset-password': { heading: 'Back in a minute', tab: 'Reset password' },
}

const POINTS = ['Pick a template', 'Fill in a simple form', 'Press Run']

// Still rings in the background of the brand panel. No animation here.
function RipplePattern() {
  return (
    <svg className="pointer-events-none absolute -right-24 -bottom-24 h-[420px] w-[420px] text-white/10" viewBox="0 0 200 200" aria-hidden="true">
      {[30, 52, 74, 96].map((r) => (
        <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="currentColor" strokeWidth="1" />
      ))}
    </svg>
  )
}

function BrandPanel({ heading }) {
  return (
    <aside className="relative overflow-hidden bg-pine text-white md:flex md:w-[45%] md:flex-col md:justify-between md:p-12">
      <div className="px-6 py-4 md:p-0">
        <Link to="/" className="inline-block rounded-md text-white hover:opacity-85" title="About Droplet">
          <Wordmark light />
        </Link>
      </div>
      <div className="relative hidden max-w-sm space-y-6 md:block">
        <h2 className="font-heading text-[40px] leading-tight">{heading}</h2>
        <p className="text-lg text-white/80">Build automations without writing code.</p>
        <ol className="space-y-3 text-white/85">
          {POINTS.map((point, i) => (
            <li key={point} className="flex items-center gap-3">
              <span className="flex h-7 w-7 items-center justify-center rounded-full border border-white/30 font-mono text-xs">{i + 1}</span>
              {point}
            </li>
          ))}
        </ol>
      </div>
      <p className="relative hidden text-sm text-white/50 md:block">Droplet</p>
      <RipplePattern />
    </aside>
  )
}

export default function AuthCard({ title, subtitle, children, footer }) {
  const { pathname } = useLocation()
  const brand = BRAND[pathname] ?? BRAND['/login']
  usePageTitle(brand.tab)
  return (
    <div className="flex min-h-screen flex-col bg-paper md:flex-row">
      <BrandPanel heading={brand.heading} />
      <main className="flex flex-1 flex-col items-center justify-center px-4 py-12">
        <div className="hold fade-in w-full max-w-sm space-y-6 bg-card p-8 shadow-[var(--shadow-soft)]">
          <div className="space-y-2">
            <h1 className="font-heading text-2xl text-ink">{title}</h1>
            {subtitle && <p className="text-sm text-ink-muted">{subtitle}</p>}
          </div>
          {children}
        </div>
        {footer && <div className="mt-6 text-sm text-ink-muted">{footer}</div>}
      </main>
    </div>
  )
}