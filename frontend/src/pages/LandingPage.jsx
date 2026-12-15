// Public landing page (UI direction v2, Fayzan items 1 and 2).
// It opens for everyone. A logged-in visitor stays here and sees
// "Go to your dashboard" instead of "Log in" and "Sign up".
// Hero with the drop and ripple, a three-step "how it works", template cards
// with app logos and a small ripple on hover, then a footer.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Wordmark } from '@/components/brand/DropletMark'
import AppIcon from '@/components/common/AppIcon'
import { useAuth } from '@/context/AuthContext'
import { appName } from '@/lib/apps'
import usePageTitle from '@/lib/usePageTitle'
import { appsInWords, listTemplates } from '@/services/templateService'

const STEPS = [
  ['Pick a template', 'Start from a ready-made automation, or a blank page.'],
  ['Fill in a simple form', 'Choose the Slack channel, the sheet or the folder from simple lists.'],
  ['Press Run', 'Droplet does the work and shows what happened at every step, in plain words.'],
]

const buttonPrimary = 'press inline-block bg-accent px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-hover active:bg-accent-pressed'
const buttonSecondary = 'press inline-block bg-card px-4 py-2 text-sm font-semibold text-ink hover:bg-mist'

function Nav({ loggedIn }) {
  const { user, signOut } = useAuth()
  return (
    <header className="border-b border-line bg-paper">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4" aria-label="Main">
        <Link to="/" className="rounded-md text-ink">
          <Wordmark />
        </Link>
        <div className="flex items-center gap-4 whitespace-nowrap text-sm sm:gap-6">
          <a href="#how-it-works" className="hidden text-ink hover:text-accent sm:inline">How it works</a>
          <a href="#templates" className="hidden text-ink hover:text-accent sm:inline">Templates</a>
          {loggedIn ? (
            <>
              <span className="hidden max-w-[220px] truncate text-ink-muted md:inline" title={user?.email}>
                Logged in as <span className="font-semibold text-ink">{user?.email}</span>
              </span>
              <button type="button" onClick={signOut} className="cursor-pointer text-ink hover:text-accent">
                Log out
              </button>
              <Link to="/home" className={buttonPrimary}>Go to your dashboard</Link>
            </>
          ) : (
            <>
              <Link to="/login" className="text-ink hover:text-accent">Log in</Link>
              <Link to="/signup" className={buttonSecondary}>Sign up</Link>
            </>
          )}
        </div>
      </nav>
    </header>
  )
}

// A water drop forms, falls onto a still surface, splashes, and rings spread
// and fade; then it repeats gently (9 seconds). Shading comes from SVG
// gradients; the motion is CSS in index.css.
function RippleArt() {
  return (
    <svg viewBox="0 0 360 320" className="h-auto w-full max-w-[260px] sm:max-w-[400px]" aria-hidden="true">
      <defs>
        <radialGradient id="drop-body" cx="38%" cy="62%" r="70%">
          <stop offset="0%" stopColor="#d9f0ff" />
          <stop offset="30%" stopColor="#7cc4f2" />
          <stop offset="70%" stopColor="#2f86d0" />
          <stop offset="100%" stopColor="#0f4c8c" />
        </radialGradient>
        <linearGradient id="drop-rim" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" stopOpacity="0.7" />
          <stop offset="60%" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
        <radialGradient id="water" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#cfe9fa" stopOpacity="0.95" />
          <stop offset="55%" stopColor="#e3f2fb" stopOpacity="0.7" />
          <stop offset="100%" stopColor="#f2f5f4" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="ring" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#9fd3f5" stopOpacity="0.2" />
          <stop offset="50%" stopColor="#2f86d0" />
          <stop offset="100%" stopColor="#9fd3f5" stopOpacity="0.2" />
        </linearGradient>
      </defs>

      {/* still water */}
      <ellipse cx="180" cy="256" rx="176" ry="46" fill="url(#water)" />

      {/* rings, widest first so the newest sits on top */}
      <g fill="none" stroke="url(#ring)">
        <ellipse className="ripple-ring" cx="180" cy="256" rx="70" ry="15" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        <ellipse className="ripple-ring" cx="180" cy="256" rx="115" ry="25" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        <ellipse className="ripple-ring" cx="180" cy="256" rx="160" ry="35" strokeWidth="1" vectorEffect="non-scaling-stroke" />
      </g>

      {/* the drop's shadow on the water grows as it falls */}
      <ellipse className="ripple-shadow" cx="180" cy="257" rx="20" ry="4" fill="#0f4c8c" />

      {/* splash */}
      <g fill="#5aa9e6">
        <circle className="ripple-splash" cx="170" cy="248" r="2.4" />
        <circle className="ripple-splash" cx="181" cy="244" r="3" />
        <circle className="ripple-splash" cx="192" cy="248" r="2.2" />
      </g>

      {/* the drop */}
      <g className="ripple-drop">
        <path d="M180 46c-4 9-36 46-36 74a36 36 0 0 0 72 0c0-28-32-65-36-74z" fill="url(#drop-body)" />
        <path d="M180 46c-4 9-36 46-36 74a36 36 0 0 0 72 0c0-28-32-65-36-74z" fill="none" stroke="url(#drop-rim)" strokeWidth="1.5" />
        <ellipse cx="166" cy="112" rx="6" ry="13" fill="#ffffff" opacity="0.6" transform="rotate(-22 166 112)" />
        <circle cx="194" cy="138" r="3" fill="#ffffff" opacity="0.35" />
      </g>
    </svg>
  )
}

function Hero({ loggedIn }) {
  return (
    <section className="mx-auto flex max-w-6xl flex-col-reverse items-center gap-10 px-6 py-16 sm:py-24 md:flex-row md:justify-between">
      <div className="max-w-2xl">
        <h1 className="font-heading text-[36px] leading-tight text-ink sm:text-[52px]">
          Let your apps do the{' '}
          <span className="underline decoration-sun decoration-[6px] underline-offset-[8px]">busywork</span>.
        </h1>
        <p className="mt-6 max-w-xl text-lg text-ink-muted">
          Droplet connects the apps you already use, like Slack, Google Sheets and Google Drive, and runs simple tasks for you. You build them by picking from lists, with no code.
        </p>
        <div className="mt-10">
          <Link to={loggedIn ? '/home' : '/signup'} className={buttonPrimary}>
            {loggedIn ? 'Go to your dashboard' : 'Start building'}
          </Link>
        </div>
      </div>
      <RippleArt />
    </section>
  )
}

function HowItWorks() {
  return (
    <section id="how-it-works" className="border-y border-line bg-card">
      <div className="mx-auto max-w-6xl px-6 py-16">
        <h2 className="font-heading text-2xl text-ink">How it works</h2>
        <ol className="mt-8 grid gap-10 sm:grid-cols-3">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="space-y-2">
              <p className="flex h-9 w-9 items-center justify-center rounded-full bg-mist font-mono text-sm font-semibold text-accent-pressed">{i + 1}</p>
              <h3 className="text-lg">{title}</h3>
              <p className="text-ink-muted">{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function providersOf(template) {
  return [...new Set((template.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))]
}

function TemplateCard({ template, loggedIn }) {
  const [ripples, setRipples] = useState([])
  const providers = providersOf(template)

  function onMouseEnter(e) {
    const box = e.currentTarget.getBoundingClientRect()
    const ripple = { id: Date.now(), x: e.clientX - box.left, y: e.clientY - box.top }
    setRipples((rs) => [...rs.slice(-2), ripple])
  }

  return (
    <li onMouseEnter={onMouseEnter} className="press relative flex flex-col justify-between gap-6 overflow-hidden bg-card p-6">
      {ripples.map((r) => (
        <span
          key={r.id}
          className="hover-ripple"
          style={{ left: r.x, top: r.y }}
          onAnimationEnd={() => setRipples((rs) => rs.filter((x) => x.id !== r.id))}
        />
      ))}
      <div className="relative space-y-3">
        <div className="flex items-center gap-1.5">
          {providers.length > 0
            ? providers.map((p) => <AppIcon key={p} provider={p} size={16} />)
            : <AppIcon typeId="trigger.manual" size={16} />}
        </div>
        <h3 className="text-lg font-semibold">{template.name}</h3>
        <p className="text-sm text-ink-muted">{template.description}</p>
      </div>
      <div className="relative flex items-center justify-between border-t border-line pt-4">
        <p className="text-sm">
          <span className="text-ink-muted">Uses: </span>
          {providers.length ? providers.map((p) => appName(p) ?? p).join(', ') : appsInWords(template)}
        </p>
        <Link
          to={loggedIn ? '/workflows' : '/signup'}
          state={{ template: template.template_id }}
          className="text-sm font-semibold text-accent hover:underline"
        >
          Use this
        </Link>
      </div>
    </li>
  )
}

function Templates({ loggedIn }) {
  const [state, setState] = useState({ loading: true, templates: [], failed: false })

  useEffect(() => {
    listTemplates()
      .then((templates) => setState({ loading: false, templates, failed: false }))
      .catch(() => setState({ loading: false, templates: [], failed: true }))
  }, [])

  return (
    <section id="templates" className="mx-auto max-w-6xl px-6 py-16">
      <h2 className="font-heading text-2xl text-ink">Start from a template</h2>
      <p className="mt-2 text-ink-muted">Each one is ready to run once you pick your channel, sheet or page.</p>
      {state.loading && <p className="mt-8 text-ink-muted">Loading templates…</p>}
      {state.failed && <p className="mt-8 text-ink-muted">Templates can't be shown right now. Sign up to see them all.</p>}
      {!state.loading && !state.failed && state.templates.length === 0 && (
        <p className="mt-8 text-ink-muted">No templates yet.</p>
      )}
      {state.templates.length > 0 && (
        <ul className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {state.templates.map((t) => <TemplateCard key={t.template_id} template={t} loggedIn={loggedIn} />)}
        </ul>
      )}
    </section>
  )
}

function Footer({ loggedIn }) {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-8 text-sm text-ink-muted">
        <Wordmark size={18} className="text-ink-muted" />
        <div className="flex gap-6">
          {loggedIn ? (
            <Link to="/home" className="hover:text-accent">Your dashboard</Link>
          ) : (
            <>
              <Link to="/login" className="hover:text-accent">Log in</Link>
              <Link to="/signup" className="hover:text-accent">Sign up</Link>
            </>
          )}
        </div>
      </div>
    </footer>
  )
}

export default function LandingPage() {
  const { user } = useAuth()
  const loggedIn = Boolean(user)
  usePageTitle(null)
  return (
    <div className="min-h-screen bg-paper">
      <Nav loggedIn={loggedIn} />
      <main>
        <Hero loggedIn={loggedIn} />
        <HowItWorks />
        <Templates loggedIn={loggedIn} />
      </main>
      <Footer loggedIn={loggedIn} />
    </div>
  )
}