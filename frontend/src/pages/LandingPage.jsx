// Public landing page (UI direction v2, Fayzan items 1 and 2; more personality in demo-eve F5).
// It opens for everyone. A logged-in visitor stays here and sees
// "Go to your dashboard" instead of "Log in" and "Sign up".
// From the top: a bold hero with the drop and ripple, a strip of the apps it works
// with, a live demo (a trigger wires itself to Slack and the message lands), how it
// works in 3 steps that rise in as you scroll, template cards, and a closing
// sign-up band. Everything stacks into one column on a phone.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, ClipboardList, LayoutTemplate, Play } from 'lucide-react'
import DropletMark, { Wordmark } from '@/components/brand/DropletMark'
import AppIcon from '@/components/common/AppIcon'
import DemoCanvas from '@/components/landing/DemoCanvas'
import { useAuth } from '@/context/AuthContext'
import { appName } from '@/lib/apps'
import usePageTitle from '@/lib/usePageTitle'
import { appsInWords, listTemplates } from '@/services/templateService'

const STEPS = [
  ['Pick a template', 'Start from a ready-made automation, or a blank page.', LayoutTemplate],
  ['Fill in a simple form', 'Choose the Slack channel, the sheet or the folder from simple lists.', ClipboardList],
  ['Press Run', 'Droplet does the work and shows what happened at every step, in plain words.', Play],
]

// The apps Droplet can use today. Only these, so the strip never promises more.
const LIVE_APPS = ['slack', 'google_sheets', 'google_drive']

// Adds "is-in" once the element scrolls into view, so .reveal can rise in.
function useReveal() {
  const ref = useRef(null)
  const [shown, setShown] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el || typeof IntersectionObserver === 'undefined') return setShown(true)
    const watcher = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShown(true)
          watcher.disconnect()
        }
      },
      { threshold: 0.15 },
    )
    watcher.observe(el)
    return () => watcher.disconnect()
  }, [])
  return [ref, shown]
}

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
    <section className="mx-auto flex max-w-6xl flex-col-reverse items-center gap-10 px-6 pt-14 pb-10 sm:pt-20 md:flex-row md:justify-between">
      <div className="max-w-2xl">
        <p className="inline-flex items-center gap-2 rounded-full border border-line bg-card px-3 py-1 text-xs font-semibold text-ink-muted">
          <span className="h-2 w-2 rounded-full bg-success" aria-hidden="true" /> No code. Just a short form.
        </p>
        <h1 className="mt-5 font-heading text-[40px] leading-[1.05] tracking-tight text-ink sm:text-[64px]">
          Let your apps do the{' '}
          <span className="underline decoration-sun decoration-[6px] underline-offset-[8px]">busywork</span>.
        </h1>
        <p className="mt-6 max-w-xl text-lg text-ink-muted">
          Droplet connects the apps you already use, like Slack, Google Sheets and Google Drive, and runs simple tasks for you. You build them by picking from lists, with no code.
        </p>
        <div className="mt-10 flex flex-wrap items-center gap-4">
          <Link to={loggedIn ? '/home' : '/signup'} className={`${buttonPrimary} inline-flex items-center gap-2 px-6 py-3 text-base`}>
            {loggedIn ? 'Go to your dashboard' : 'Start building'} <ArrowRight size={18} aria-hidden="true" />
          </Link>
          <a href="#see-it-run" className="text-sm font-semibold text-ink hover:text-accent">See it run</a>
        </div>
      </div>
      <RippleArt />
    </section>
  )
}

function AppStrip() {
  return (
    <section aria-label="Apps Droplet works with" className="mx-auto max-w-6xl px-6 pb-12">
      <div className="flex flex-wrap items-center gap-x-8 gap-y-3 text-sm text-ink-muted">
        <span className="font-semibold text-ink">Works with</span>
        {LIVE_APPS.map((p) => (
          <span key={p} className="inline-flex items-center gap-2 font-semibold text-ink">
            <AppIcon provider={p} size={20} tile={false} /> {appName(p)}
          </span>
        ))}
        <span>More apps on the way</span>
      </div>
    </section>
  )
}

function SeeItRun() {
  return (
    <section id="see-it-run" className="mx-auto max-w-6xl scroll-mt-6 px-6 pb-16">
      <div className="hold overflow-hidden bg-card">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-3">
          <p className="text-sm font-semibold text-ink">Morning update to Slack</p>
          <p className="font-mono text-xs text-ink-muted">This is what a run looks like</p>
        </div>
        <div className="bg-paper p-3 sm:p-6">
          <div className="mx-auto max-w-3xl">
            <DemoCanvas />
          </div>
        </div>
      </div>
    </section>
  )
}

function HowItWorks() {
  const [ref, shown] = useReveal()
  return (
    <section id="how-it-works" className="border-y border-line bg-card">
      <div className="mx-auto max-w-6xl px-6 py-16">
        <h2 className="font-heading text-3xl text-ink">How it works</h2>
        <ol ref={ref} className="relative mt-10 grid gap-10 sm:grid-cols-3">
          <span className="absolute top-6 right-[16%] left-[16%] hidden border-t-2 border-dashed border-line sm:block" aria-hidden="true" />
          {STEPS.map(([title, text, Icon], i) => (
            <li key={title} className={`reveal relative space-y-3 ${shown ? 'is-in' : ''}`} style={{ transitionDelay: `${i * 180}ms` }}>
              <p className="relative flex h-12 w-12 items-center justify-center rounded-xl bg-accent text-white shadow-[var(--shadow-soft)]">
                <Icon size={22} aria-hidden="true" />
                <span className="absolute -top-2 -right-2 flex h-6 w-6 items-center justify-center rounded-full border border-line bg-card font-mono text-xs font-semibold text-ink">{i + 1}</span>
              </p>
              <h3 className="text-lg font-semibold">{title}</h3>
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
      <p className="mt-2 text-ink-muted">Each one is ready to run once you pick your channel, sheet or folder.</p>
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

function SignUpBand({ loggedIn }) {
  return (
    <section className="bg-pine text-white">
      <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-6 py-14 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          <DropletMark size={44} light />
          <div>
            <h2 className="font-heading text-3xl">Your first automation is two minutes away.</h2>
            <p className="mt-1 text-white/75">Pick a template, fill in a short form, press Run.</p>
          </div>
        </div>
        <Link
          to={loggedIn ? '/home' : '/signup'}
          className="press inline-flex shrink-0 items-center gap-2 bg-card px-6 py-3 font-semibold text-ink hover:bg-mist"
        >
          {loggedIn ? 'Go to your dashboard' : 'Create your account'} <ArrowRight size={18} aria-hidden="true" />
        </Link>
      </div>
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
        <AppStrip />
        <SeeItRun />
        <HowItWorks />
        <Templates loggedIn={loggedIn} />
        <SignUpBand loggedIn={loggedIn} />
      </main>
      <Footer loggedIn={loggedIn} />
    </div>
  )
}