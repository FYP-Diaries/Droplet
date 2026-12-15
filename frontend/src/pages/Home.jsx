// Home (/home): the first page after login. One calm page, four blocks, no
// charts (UI notes, "Revision for the 30% demo"):
//   1. A greeting and one main action, New workflow.
//   2. Recent workflows: the latest five, with app logos, status and last run.
//   3. Recent runs: the latest five, and today's runs out of the daily 15.
//   4. Suggested for you: three templates picked from the welcome answers
//      (user_metadata.onboarding goals and apps), or the most popular three.
//   5. Your apps: what is connected now, and what is coming soon.
// Each block links to its full page (Workflows, Run history).
import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Plus, Sparkles } from 'lucide-react'
import { Button, Notice, StatusLabel } from '@/components/ui'
import AppIcon from '@/components/common/AppIcon'
import EmptyDrop from '@/components/common/EmptyDrop'
import { useAuth } from '@/context/AuthContext'
import { APPS } from '@/lib/apps'
import { syncTimezone } from '@/lib/timezone'
import { listApps } from '@/services/optionsService'
import { listRuns } from '@/services/runService'
import { appsInWords, listTemplates } from '@/services/templateService'
import { createFromTemplate, getLastRuns, listWorkflows } from '@/services/workflowService'

const DAILY_LIMIT = 15
const SHOWN = 5

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

const when = (iso) => (iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '')

// "4:37 PM" for today, "Dec 13" for earlier days.
const shortWhen = (iso) =>
  startedToday(iso)
    ? new Date(iso).toLocaleTimeString([], { timeStyle: 'short' })
    : new Date(iso).toLocaleDateString([], { month: 'short', day: 'numeric' })

// Runs since midnight here. The backend counts in the user's saved time zone,
// which syncTimezone keeps equal to this browser's.
const startedToday = (iso) => iso && new Date(iso) >= new Date(new Date().setHours(0, 0, 0, 0))

function Block({ title, link, linkText, children }) {
  return (
    <section className="rounded-xl border border-line bg-card p-5">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-base font-semibold text-ink">{title}</h2>
        {link && (
          <Link to={link} className="flex items-center gap-1 text-sm text-accent hover:underline">
            {linkText}
            <ArrowRight size={14} aria-hidden="true" />
          </Link>
        )}
      </div>
      {children}
    </section>
  )
}

function Logos({ apps = [] }) {
  if (apps.length === 0) return <AppIcon typeId="trigger.manual" size={14} />
  return (
    <span className="flex -space-x-1.5">
      {apps.map((p) => (
        <AppIcon key={p} provider={p} size={14} className="ring-2 ring-card" />
      ))}
    </span>
  )
}

function RecentWorkflows({ workflows, lastRuns }) {
  if (workflows === null) return <p className="text-sm text-ink-muted">Loading…</p>
  if (workflows.length === 0)
    return (
      <EmptyDrop compact title="No workflows yet" text="Every workflow starts with a single drop. Try one of the suggestions below, or press New workflow." />
    )
  return (
    <ul className="divide-y divide-line">
      {workflows.slice(0, SHOWN).map((wf) => {
        const run = lastRuns[wf.workflow_id]
        return (
          <li key={wf.workflow_id}>
            <Link to={`/workflows/${wf.workflow_id}`} className="group flex items-center gap-3 py-2.5">
              <Logos apps={wf.apps} />
              <span className="min-w-0 flex-1 truncate font-medium text-ink group-hover:text-accent">{wf.title}</span>
              <StatusLabel status={wf.is_valid ? 'valid' : 'draft'} />
              <span className="hidden w-40 text-right text-xs text-ink-muted sm:block">
                {run ? `Ran ${when(run.queued_at)}` : 'Not run yet'}
              </span>
            </Link>
          </li>
        )
      })}
    </ul>
  )
}

function RecentRuns({ runs }) {
  if (runs === null) return <p className="text-sm text-ink-muted">Loading…</p>
  const today = runs.filter((r) => startedToday(r.queued_at)).length
  return (
    <>
      <p className="mb-3 text-sm text-ink-muted">
        <span className="font-semibold text-ink">{today}</span> of {DAILY_LIMIT} runs used today
      </p>
      <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <div className="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, (today / DAILY_LIMIT) * 100)}%` }} />
      </div>
      {runs.length === 0 ? (
        <EmptyDrop compact title="Nothing has run yet" text="Open a workflow and press Run. Each run shows up here." />
      ) : (
        <ul className="divide-y divide-line">
          {runs.slice(0, SHOWN).map((r) => (
            <li key={r.log_id}>
              <Link to={`/runs/${r.log_id}`} className="group flex items-center gap-3 py-2.5">
                <StatusLabel status={r.status} />
                <span className="min-w-0 flex-1 truncate text-sm text-ink group-hover:text-accent">
                  {r.workflow_title ?? 'Deleted workflow'}
                </span>
                <span className="shrink-0 text-xs text-ink-muted">{shortWhen(r.queued_at)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

// Suggested for you. Answers from the welcome questions map to template
// categories and apps; with no answers, the three most popular templates.
const POPULAR = ['slack-message-with-time', 'sheet-log-and-slack', 'drive-run-report']
const GOAL_CATEGORY = {
  reminders: 'Notifications',
  team_updates: 'Notifications',
  social_posts: 'Notifications',
  files_reports: 'Files',
  sheets_logging: 'Spreadsheets',
}

function pickSuggestions(templates, onboarding) {
  const goals = onboarding?.goals ?? []
  const apps = onboarding?.apps ?? []
  const popular = (t) => {
    const i = POPULAR.indexOf(t.template_id)
    return i === -1 ? 0 : 3 - i
  }
  const score = (t) => {
    const providers = new Set((t.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))
    let s = 0
    for (const g of goals) if (GOAL_CATEGORY[g] === t.category) s += 10
    for (const a of apps) if (providers.has(a)) s += 6
    return s + popular(t)
  }
  return [...templates]
    .filter((t) => t.template_id !== 'practice-run')
    .sort((a, b) => score(b) - score(a))
    .slice(0, 3)
}

function Suggestions({ onboarding }) {
  const navigate = useNavigate()
  const [templates, setTemplates] = useState(null)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    listTemplates()
      .then(setTemplates)
      .catch(() => setTemplates([]))
  }, [])
  if (templates === null) return <p className="text-sm text-ink-muted">Loading…</p>
  const picks = pickSuggestions(templates, onboarding)
  if (picks.length === 0) return <p className="text-sm text-ink-muted">No suggestions right now.</p>
  const use = async (id) => {
    setBusy(id)
    setError(null)
    try {
      const wf = await createFromTemplate(id)
      navigate(`/workflows/${wf.workflow_id}`)
    } catch (e) {
      setError(e.message)
      setBusy(null)
    }
  }
  return (
    <>
      {error && <Notice tone="error">{error}</Notice>}
      <ul className="grid gap-3 md:grid-cols-3">
        {picks.map((t) => {
          const providers = [...new Set((t.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))]
          return (
            <li key={t.template_id}>
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => use(t.template_id)}
                className="group flex h-full w-full flex-col rounded-lg border border-line p-4 text-left transition hover:-translate-y-0.5 hover:border-accent/40 hover:shadow-sm focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-60"
              >
                <span className="mb-2 flex items-center gap-2">
                  <Logos apps={providers} />
                  <span className="text-xs text-ink-muted">{appsInWords(t)}</span>
                </span>
                <span className="font-semibold text-ink group-hover:text-accent">{t.name}</span>
                <span className="mt-1 flex-1 text-sm text-ink-muted">{t.description}</span>
                <span className="mt-3 flex items-center gap-1 text-sm font-medium text-accent">
                  {busy === t.template_id ? 'Creating…' : 'Use this'}
                  <ArrowRight size={14} aria-hidden="true" />
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </>
  )
}

// Connected apps come from the backend; every other app Droplet knows about is
// shown greyed out as "Coming soon".
function YourApps({ apps }) {
  if (apps === null) return <p className="text-sm text-ink-muted">Loading…</p>
  const ready = apps.filter((a) => APPS[a.provider])
  // Notion is left out for now (review scope: Slack, Google Sheets, Google Drive).
  const later = Object.keys(APPS).filter((p) => p !== 'notion' && !ready.some((a) => a.provider === p))
  return (
    <>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {ready.map((a) => (
          <li key={a.provider} className="flex items-center gap-2.5 rounded-lg border border-line px-3 py-2">
            <AppIcon provider={a.provider} size={16} />
            <span>
              <span className="block text-sm font-semibold text-ink">{APPS[a.provider].name}</span>
              <span className={`flex items-center gap-1 text-xs ${a.ready ? 'text-success' : 'text-ink-muted'}`}>
                <span className={`h-1.5 w-1.5 rounded-full ${a.ready ? 'bg-success' : 'bg-ink-muted'}`} aria-hidden="true" />
                {a.ready ? 'Connected' : 'Not set up'}
              </span>
            </span>
          </li>
        ))}
        {later.map((p) => (
          <li key={p} className="flex items-center gap-2.5 rounded-lg border border-dashed border-line px-3 py-2">
            <AppIcon provider={p} size={16} muted />
            <span>
              <span className="block text-sm font-semibold text-ink-muted">{APPS[p].name}</span>
              <span className="text-xs text-ink-muted">Coming soon</span>
            </span>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-ink-muted">
        For now, connected apps use Droplet's shared demo accounts. Connecting your own accounts is coming soon.
      </p>
    </>
  )
}

export default function Home() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [workflows, setWorkflows] = useState(null)
  const [lastRuns, setLastRuns] = useState({})
  const [runs, setRuns] = useState(null)
  const [apps, setApps] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    syncTimezone()
    Promise.all([listWorkflows(), getLastRuns()])
      .then(([list, latest]) => {
        setWorkflows(list)
        setLastRuns(latest)
      })
      .catch((e) => setError(e.message))
    listRuns({ limit: 50 })
      .then(setRuns)
      .catch(() => setRuns([]))
    listApps()
      .then(setApps)
      .catch(() => setApps([]))
  }, [])

  const firstName = (user?.user_metadata?.full_name ?? '').trim().split(' ')[0]

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-5xl space-y-5 p-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-ink">
              {greeting()}
              {firstName ? `, ${firstName}` : ''}
            </h1>
            <p className="mt-1 text-sm text-ink-muted">Here's what's happening with your automations.</p>
          </div>
          <Button onClick={() => navigate('/workflows?new=1')}>
            <span className="flex items-center gap-1.5">
              <Plus size={16} aria-hidden="true" />
              New workflow
            </span>
          </Button>
        </div>

        {error && <Notice tone="error">{error}</Notice>}

        <div className="grid gap-5 lg:grid-cols-5">
          <div className="lg:col-span-3">
            <Block title="Recent workflows" link="/workflows" linkText="See all">
              <RecentWorkflows workflows={workflows} lastRuns={lastRuns} />
            </Block>
          </div>
          <div className="lg:col-span-2">
            <Block title="Recent runs" link="/runs" linkText="Run history">
              <RecentRuns runs={runs} />
            </Block>
          </div>
        </div>

        <Block
          title={
            <span className="flex items-center gap-2">
              <Sparkles size={16} aria-hidden="true" className="text-accent" />
              Suggested for you
            </span>
          }
        >
          <Suggestions onboarding={user?.user_metadata?.onboarding} />
        </Block>

        <Block title="Your apps">
          <YourApps apps={apps} />
        </Block>
      </div>
    </div>
  )
}