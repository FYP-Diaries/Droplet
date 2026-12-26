// Frame for the login, sign-up and reset screens (UI direction v2, Fayzan item 3).
// The window splits about 45 / 55: a deep pine brand panel on the left (the
// floating drop plus one friendly line, demo-eve F5) and the form card on the
// right. On a phone the brand panel shrinks to a strip at the top.
// The panel's words change with the screen, so the pages only pass their card.
import { Link, useLocation } from 'react-router-dom'
import DropletMark, { Wordmark } from '@/components/brand/DropletMark'
import usePageTitle from '@/lib/usePageTitle'

const BRAND = {
  '/login': { heading: 'Welcome back', line: 'Your automations kept their place. Pick up where you left off.', tab: 'Log in' },
  '/signup': {
    heading: 'Start automating in minutes',
    line: 'Your first automation takes about two minutes: pick a template, fill in a short form, press Run.',
    tab: 'Sign up',
  },
  '/reset-password': { heading: 'Back in a minute', line: "It happens to everyone. We'll email you a code, then you choose a new password.", tab: 'Reset password' },
}

// The drop floats gently over water, and soft rings spread under it.
// The motion is CSS in index.css (brand-drop, brand-ring).
function FloatingDrop() {
  return (
    <div className="relative mx-auto flex h-48 w-48 items-end justify-center" aria-hidden="true">
      <svg className="absolute bottom-0 left-1/2 h-16 w-48 -translate-x-1/2 overflow-visible" viewBox="0 0 192 64">
        {[0, 1, 2].map((i) => (
          <ellipse key={i} className="brand-ring" style={{ animationDelay: `${i * 1.2}s` }} cx="96" cy="40" rx="80" ry="18" fill="none" stroke="white" strokeWidth="1.5" />
        ))}
      </svg>
      <div className="brand-drop mb-8">
        <DropletMark size={112} light />
      </div>
    </div>
  )
}

// Still rings in the corner of the brand panel.
function RipplePattern() {
  return (
    <svg className="pointer-events-none absolute -right-24 -bottom-24 h-[420px] w-[420px] text-white/10" viewBox="0 0 200 200" aria-hidden="true">
      {[30, 52, 74, 96].map((r) => (
        <circle key={r} cx="100" cy="100" r={r} fill="none" stroke="currentColor" strokeWidth="1" />
      ))}
    </svg>
  )
}

function BrandPanel({ heading, line }) {
  return (
    <aside className="relative overflow-hidden bg-pine text-white md:flex md:w-[45%] md:flex-col md:justify-between md:p-12">
      <div className="px-6 py-4 md:p-0">
        <Link to="/" className="inline-block rounded-md text-white hover:opacity-85" title="About Droplet">
          <Wordmark light />
        </Link>
      </div>
      <div className="relative hidden max-w-sm space-y-6 md:block">
        <FloatingDrop />
        <h2 className="font-heading text-[40px] leading-tight">{heading}</h2>
        <p className="text-lg text-white/80">{line}</p>
      </div>
      <p className="relative hidden text-sm text-white/50 md:block">No code. Just your apps, working together.</p>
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
      <BrandPanel heading={brand.heading} line={brand.line} />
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