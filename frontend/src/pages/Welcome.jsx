// The welcome survey (/welcome, demo-eve spec F2). It shows once, after the first login.
// Five short questions, one per screen, answered by tapping big tiles.
// The answers are saved in Supabase user metadata (see lib/onboarding.js):
//   user.user_metadata.onboarding = { role, goals: [], apps: [], familiarity,
//                                     team_size, completed_at | null, skipped_at | null }
// Then a short "Here's where to start" screen suggests 2 or 3 templates.
// Lives outside the AppShell, so there is no top bar here, only the wordmark.
import { useEffect, useMemo, useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import {
  ArrowLeft,
  ArrowRight,
  Bell,
  Briefcase,
  Building,
  Building2,
  Check,
  CircleHelp,
  Clapperboard,
  Code,
  Ellipsis,
  FileText,
  Footprints,
  GraduationCap,
  Megaphone,
  MessageCircle,
  MessagesSquare,
  Presentation,
  Rocket,
  Share2,
  Sheet,
  Sprout,
  SquareKanban,
  Store,
  User,
  Users,
} from 'lucide-react'
import { Wordmark } from '@/components/brand/DropletMark'
import AppIcon from '@/components/common/AppIcon'
import { Button, Notice } from '@/components/ui'
import { useAuth } from '@/context/AuthContext'
import { supabase } from '@/lib/supabase'
import { needsOnboarding } from '@/lib/onboarding'
import usePageTitle from '@/lib/usePageTitle'
import { appsInWords, listTemplates } from '@/services/templateService'
import { createFromTemplate } from '@/services/workflowService'

// Each choice has a value (saved), a label (shown) and a picture:
// an app logo when it is one of our apps, otherwise a line icon.
const QUESTIONS = [
  {
    key: 'role',
    title: 'What describes you best?',
    hint: 'This helps us show examples that fit your day.',
    choices: [
      { value: 'student', label: 'Student', icon: GraduationCap },
      { value: 'office', label: 'Office or admin', icon: Briefcase },
      { value: 'teacher', label: 'Teacher', icon: Presentation },
      { value: 'creator', label: 'Content creator', icon: Clapperboard },
      { value: 'small_business', label: 'Small business', icon: Store },
      { value: 'developer', label: 'Developer', icon: Code },
      { value: 'other', label: 'Something else', icon: Ellipsis },
    ],
  },
  {
    key: 'goals',
    multi: true,
    title: 'What do you want to automate first?',
    hint: 'Pick as many as you like.',
    choices: [
      { value: 'reminders', label: 'Reminders', icon: Bell },
      { value: 'files_reports', label: 'Saving files and reports', icon: FileText },
      { value: 'sheets_logging', label: 'Logging to sheets', icon: Sheet },
      { value: 'team_updates', label: 'Team updates', icon: Megaphone },
      { value: 'social_posts', label: 'Social posts', icon: Share2 },
      { value: 'not_sure', label: 'Not sure yet', icon: CircleHelp },
    ],
  },
  {
    key: 'apps',
    multi: true,
    title: 'Which apps do you use most?',
    hint: 'Pick as many as you like.',
    choices: [
      { value: 'slack', label: 'Slack', provider: 'slack' },
      { value: 'google_sheets', label: 'Google Sheets', provider: 'google_sheets' },
      { value: 'google_drive', label: 'Google Drive', provider: 'google_drive' },
      { value: 'gmail', label: 'Gmail', provider: 'gmail' },
      { value: 'google_calendar', label: 'Google Calendar', provider: 'google_calendar' },
      { value: 'notion', label: 'Notion', provider: 'notion' },
      { value: 'teams', label: 'Microsoft Teams', icon: MessagesSquare },
      { value: 'trello', label: 'Trello', icon: SquareKanban },
      { value: 'whatsapp', label: 'WhatsApp', icon: MessageCircle },
      { value: 'other', label: 'Something else', icon: Ellipsis },
    ],
  },
  {
    key: 'familiarity',
    title: 'How familiar are you with automation?',
    hint: "There's no wrong answer. Droplet is made for beginners.",
    choices: [
      { value: 'new', label: 'New to it', icon: Sprout },
      { value: 'tried', label: 'Tried a little', icon: Footprints },
      { value: 'often', label: 'Use it often', icon: Rocket },
    ],
  },
  {
    key: 'team_size',
    title: 'How big is your team?',
    hint: 'Count the people who would use your automations.',
    choices: [
      { value: 'solo', label: 'Just me', icon: User },
      { value: '2_10', label: '2 to 10', icon: Users },
      { value: '11_50', label: '11 to 50', icon: Building2 },
      { value: '50_plus', label: 'More than 50', icon: Building },
    ],
  },
]

const EMPTY = { role: null, goals: [], apps: [], familiarity: null, team_size: null }

// Which apps each goal points to, for picking templates to suggest.
const GOAL_APPS = {
  sheets_logging: ['google_sheets'],
  files_reports: ['google_drive'],
  team_updates: ['slack'],
  reminders: ['slack'],
}

// Score each template by how many of the person's apps and goals it uses,
// and return the best 3. Beginners also get the practice run.
function suggestTemplates(templates, answers) {
  const wanted = new Set([...answers.apps, ...answers.goals.flatMap((g) => GOAL_APPS[g] ?? [])])
  const scored = templates.map((t, order) => {
    const providers = new Set((t.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))
    let score = [...providers].filter((p) => wanted.has(p)).length * 2
    if (providers.size === 0 && answers.familiarity === 'new') score += 3
    return { t, score, order }
  })
  scored.sort((a, b) => b.score - a.score || a.order - b.order)
  return scored.slice(0, 3).map((s) => s.t)
}

function Tile({ choice, selected, multi, onPick }) {
  const Icon = choice.icon
  return (
    <button
      type="button"
      role={multi ? 'checkbox' : 'radio'}
      aria-checked={selected}
      onClick={onPick}
      className={`press relative flex min-h-28 cursor-pointer flex-col items-center justify-center gap-3 p-4 text-center text-sm font-semibold transition-colors ${
        selected ? 'bg-accent/10 text-ink ring-2 ring-accent' : 'bg-card text-ink hover:bg-mist'
      }`}
    >
      {selected && (
        <span className="absolute top-2 right-2 flex h-5 w-5 items-center justify-center rounded-full bg-accent text-white">
          <Check size={13} strokeWidth={3} aria-hidden="true" />
        </span>
      )}
      {choice.provider ? (
        <AppIcon provider={choice.provider} size={28} />
      ) : (
        <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-mist">
          <Icon size={24} strokeWidth={1.75} aria-hidden="true" className="text-accent" />
        </span>
      )}
      {choice.label}
    </button>
  )
}

function Progress({ step, total }) {
  return (
    <div className="space-y-2">
      <p className="text-xs font-semibold tracking-wide text-ink-muted uppercase">
        Question {step + 1} of {total}
      </p>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-line" role="progressbar" aria-valuemin={1} aria-valuemax={total} aria-valuenow={step + 1}>
        <div className="h-full rounded-full bg-accent transition-[width] duration-300" style={{ width: `${((step + 1) / total) * 100}%` }} />
      </div>
    </div>
  )
}

// After the last question: 2 or 3 templates that fit the answers.
function StartHere({ answers }) {
  const navigate = useNavigate()
  const [templates, setTemplates] = useState(null)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    listTemplates()
      .then((list) => setTemplates(Array.isArray(list) ? list : (list?.templates ?? [])))
      .catch(() => setTemplates([]))
  }, [])

  const picks = useMemo(() => (templates ? suggestTemplates(templates, answers) : []), [templates, answers])

  async function use(templateId) {
    setBusy(templateId)
    setError(null)
    try {
      const wf = await createFromTemplate(templateId)
      navigate(`/workflows/${wf.workflow_id}`)
    } catch (e) {
      setError(e.message)
      setBusy(null)
    }
  }

  return (
    <div className="fade-in space-y-6">
      <div className="space-y-2">
        <h1 className="font-heading text-3xl text-ink">Here's where to start</h1>
        <p className="text-ink-muted">These templates fit what you told us. Pick one to open it, then fill in a short form and press Run.</p>
      </div>
      {error && <Notice tone="error">{error}</Notice>}
      {templates === null && <p className="text-sm text-ink-muted">Finding templates for you…</p>}
      {templates !== null && picks.length === 0 && (
        <p className="text-sm text-ink-muted">We couldn't load the templates right now. You'll find them on your Home page.</p>
      )}
      <ul className="grid gap-3 sm:grid-cols-3">
        {picks.map((t) => {
          const providers = [...new Set((t.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))]
          return (
            <li key={t.template_id}>
              <button
                type="button"
                disabled={!!busy}
                onClick={() => use(t.template_id)}
                className="press flex h-full w-full cursor-pointer flex-col gap-3 bg-card p-4 text-left hover:bg-mist disabled:cursor-wait"
              >
                <span className="flex gap-1.5">
                  {providers.length ? providers.map((p) => <AppIcon key={p} provider={p} size={18} />) : <AppIcon typeId="trigger.manual" size={18} />}
                </span>
                <span className="font-semibold text-ink">{t.name}</span>
                {t.description && <span className="text-sm text-ink-muted">{t.description}</span>}
                <span className="mt-auto flex items-center justify-between gap-2 pt-2 text-xs text-ink-muted">
                  {appsInWords(t)}
                  <span className="shrink-0 font-semibold whitespace-nowrap text-accent">{busy === t.template_id ? 'Opening…' : 'Use this'}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
      <div className="flex justify-end">
        <Link to="/home" className="press inline-flex items-center gap-2 bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-hover">
          Go to Home <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </div>
    </div>
  )
}

export default function Welcome() {
  usePageTitle('Welcome')
  const { user } = useAuth()
  const navigate = useNavigate()
  const saved = user?.user_metadata?.onboarding
  // Answered or skipped before? Then go Home. Checked once, when the page opens,
  // so finishing the questions here still shows "Here's where to start".
  const [alreadyDone] = useState(() => !needsOnboarding(user))
  const [answers, setAnswers] = useState(() => ({ ...EMPTY, ...(saved ?? {}) }))
  const [step, setStep] = useState(0)
  const [done, setDone] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  const question = QUESTIONS[step]
  const value = answers[question.key]
  const answered = question.multi ? value.length > 0 : Boolean(value)
  const last = step === QUESTIONS.length - 1
  const firstName = (user?.user_metadata?.full_name ?? '').split(' ')[0]

  function pick(choice) {
    setAnswers((a) => {
      if (!question.multi) return { ...a, [question.key]: choice }
      const list = a[question.key]
      // "Not sure yet" and the other goals don't mix.
      if (choice === 'not_sure') return { ...a, goals: list.includes('not_sure') ? [] : ['not_sure'] }
      const next = list.includes(choice) ? list.filter((v) => v !== choice) : [...list.filter((v) => v !== 'not_sure'), choice]
      return { ...a, [question.key]: next }
    })
    // Single choice: move on by itself after a short beat, so it feels quick.
    // It moves to the question after this one, so a quick double tap can't skip a question.
    const nextStep = step + 1
    if (!question.multi && !last) setTimeout(() => setStep((s) => (s === step ? nextStep : s)), 220)
  }

  async function save(extra) {
    setSaving(true)
    setError(null)
    const { error: e } = await supabase.auth.updateUser({
      data: { onboarding: { ...answers, completed_at: null, skipped_at: null, ...extra } },
    })
    setSaving(false)
    if (e) {
      setError("We couldn't save your answers. Check your connection and try again.")
      return false
    }
    return true
  }

  async function next() {
    if (!last) return setStep(step + 1)
    if (await save({ completed_at: new Date().toISOString() })) setDone(true)
  }

  async function skip() {
    if (await save({ skipped_at: new Date().toISOString() })) navigate('/home', { replace: true })
  }

  if (alreadyDone) return <Navigate to="/home" replace />

  return (
    <div className="min-h-screen bg-paper">
      <header className="flex items-center justify-between px-6 py-4">
        <Wordmark />
        {!done && (
          <Button variant="link" onClick={skip} disabled={saving}>
            Skip for now
          </Button>
        )}
      </header>
      <main className="mx-auto w-full max-w-2xl px-4 pt-6 pb-16">
        {done ? (
          <StartHere answers={answers} />
        ) : (
          <div key={step} className="fade-in space-y-6">
            <Progress step={step} total={QUESTIONS.length} />
            <div className="space-y-2">
              {step === 0 && <p className="text-sm font-semibold text-accent">Welcome{firstName ? `, ${firstName}` : ''}! Five quick questions.</p>}
              <h1 className="font-heading text-3xl text-ink">{question.title}</h1>
              <p className="text-ink-muted">{question.hint}</p>
            </div>
            {error && <Notice tone="error">{error}</Notice>}
            <div role={question.multi ? 'group' : 'radiogroup'} aria-label={question.title} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {question.choices.map((c) => (
                <Tile
                  key={c.value}
                  choice={c}
                  multi={question.multi}
                  selected={question.multi ? value.includes(c.value) : value === c.value}
                  onPick={() => pick(c.value)}
                />
              ))}
            </div>
            <div className="flex items-center justify-between pt-2">
              <Button variant="secondary" onClick={() => setStep(step - 1)} disabled={step === 0 || saving} className="inline-flex items-center gap-2">
                <ArrowLeft size={16} aria-hidden="true" /> Back
              </Button>
              <Button onClick={next} disabled={!answered} loading={saving} className="inline-flex items-center gap-2">
                {last ? 'Finish' : 'Continue'} <ArrowRight size={16} aria-hidden="true" />
              </Button>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}