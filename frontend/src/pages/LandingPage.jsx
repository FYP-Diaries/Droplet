// Public landing page (UI direction v1, Step 1b): what a visitor sees before logging in.
// A plain storefront: nav, hero, three steps, template cards, footer.
// No pricing, testimonials, stats, icons or gradients.
import { useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import { appsInWords, listTemplates } from '@/services/templateService'

const STEPS = [
  ['Pick a template', 'Start from a ready-made automation, or a blank page.'],
  ['Connect your apps', 'Choose which Slack channel or app each step uses, from simple lists.'],
  ['Run it', 'Press Run, and see what happened at every step, in plain words.'],
]

const buttonPrimary = 'press inline-block bg-accent px-5 py-2.5 text-sm font-semibold text-white hover:bg-accent-hover active:bg-accent-pressed'
const buttonSecondary = 'press inline-block bg-card px-4 py-2 text-sm font-semibold text-ink hover:bg-mist'

function Nav() {
  return (
    <header className="border-b border-line bg-paper">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4" aria-label="Main">
        <Link to="/" className="text-xl font-semibold tracking-tight text-ink">Droplet</Link>
        <div className="flex items-center gap-4 whitespace-nowrap text-sm sm:gap-6">
          <a href="#how-it-works" className="hidden text-ink hover:text-accent sm:inline">How it works</a>
          <a href="#templates" className="hidden text-ink hover:text-accent sm:inline">Templates</a>
          <Link to="/login" className="text-ink hover:text-accent">Log in</Link>
          <Link to="/signup" className={buttonSecondary}>Sign up</Link>
        </div>
      </nav>
    </header>
  )
}

function Hero() {
  return (
    <section className="mx-auto max-w-6xl px-6 py-24">
      <h1 className="max-w-3xl text-2xl leading-tight sm:text-[48px]">
        Let your apps do the{' '}
        <span className="underline decoration-sun decoration-[6px] underline-offset-[6px]">busywork</span>.
      </h1>
      <p className="mt-6 max-w-2xl text-lg text-ink-muted">
        Droplet connects the apps you already use and runs simple tasks for you. You build them by picking from lists, with no code.
      </p>
      <div className="mt-10">
        <Link to="/signup" className={buttonPrimary}>Start free</Link>
      </div>
    </section>
  )
}

function HowItWorks() {
  return (
    <section id="how-it-works" className="border-y border-line bg-card">
      <div className="mx-auto max-w-6xl px-6 py-16">
        <h2 className="font-mono text-xs font-semibold uppercase tracking-wide text-ink-muted">How it works</h2>
        <ol className="mt-8 grid gap-10 sm:grid-cols-3">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="space-y-2">
              <p className="font-mono text-2xl font-semibold text-accent">{String(i + 1).padStart(2, '0')}</p>
              <h3 className="text-lg">{title}</h3>
              <p className="text-ink-muted">{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function TemplateCard({ template }) {
  return (
    <li className="press flex flex-col justify-between gap-6 bg-card p-6">
      <div className="space-y-2">
        <p className="font-mono text-xs uppercase tracking-wide text-ink-muted">{template.category}</p>
        <h3 className="text-lg">{template.name}</h3>
        <p className="text-sm text-ink-muted">{template.description}</p>
      </div>
      <div className="flex items-center justify-between border-t border-line pt-4">
        <p className="text-sm">
          <span className="text-ink-muted">Uses: </span>
          {appsInWords(template)}
        </p>
        <Link to="/signup" state={{ template: template.template_id }} className="text-sm font-semibold text-accent hover:underline">
          Use this
        </Link>
      </div>
    </li>
  )
}

function Templates() {
  const [state, setState] = useState({ loading: true, templates: [], failed: false })

  useEffect(() => {
    listTemplates()
      .then((templates) => setState({ loading: false, templates, failed: false }))
      .catch(() => setState({ loading: false, templates: [], failed: true }))
  }, [])

  return (
    <section id="templates" className="mx-auto max-w-6xl px-6 py-16">
      <h2 className="font-mono text-xs font-semibold uppercase tracking-wide text-ink-muted">Templates</h2>
      <p className="mt-2 text-xl">Start from one of these.</p>
      {state.loading && <p className="mt-8 text-ink-muted">Loading templates…</p>}
      {state.failed && <p className="mt-8 text-ink-muted">Templates can't be shown right now. Sign up to see them all.</p>}
      {!state.loading && !state.failed && state.templates.length === 0 && (
        <p className="mt-8 text-ink-muted">No templates yet.</p>
      )}
      {state.templates.length > 0 && (
        <ul className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {state.templates.map((t) => <TemplateCard key={t.template_id} template={t} />)}
        </ul>
      )}
    </section>
  )
}

function Footer() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-8 text-sm text-ink-muted">
        <p>Droplet</p>
        <div className="flex gap-6">
          <Link to="/login" className="hover:text-accent">Log in</Link>
          <Link to="/signup" className="hover:text-accent">Sign up</Link>
        </div>
      </div>
    </footer>
  )
}

export default function LandingPage() {
  const { user, loading } = useAuth()
  if (!loading && user) return <Navigate to="/workflows" replace />
  return (
    <div className="min-h-screen bg-paper">
      <Nav />
      <main>
        <Hero />
        <HowItWorks />
        <Templates />
      </main>
      <Footer />
    </div>
  )
}