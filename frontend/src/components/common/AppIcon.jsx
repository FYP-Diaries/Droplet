// App logos and step icons, in one place, so the step list, the canvas, the
// workflows home and run history all show the same picture for the same thing.
//
// App logos come from lib/apps.js. Steps that aren't an app (trigger,
// If / Else, loop, AI) use plain line icons from lucide-react.
import { Clock, GitBranch, Play, Repeat, Sparkles, Workflow } from 'lucide-react'
import { APPS } from '@/lib/apps'

// Line icons for steps that aren't an app, and for the step list's groups.
const STEP_ICONS = {
  'trigger.manual': Play,
  'trigger.schedule': Clock,
  condition: GitBranch,
  loop: Repeat,
  ai_agent: Sparkles,
}
const GROUP_ICONS = { Start: Play, Logic: GitBranch, AI: Sparkles }

function Logo({ app, size, title }) {
  return (
    <svg role="img" viewBox="0 0 24 24" width={size} height={size} fill={app.color} aria-label={title ?? app.name}>
      <path d={app.path} />
    </svg>
  )
}

// The picture for one step or one group.
//   <AppIcon provider="slack" />            the Slack logo
//   <AppIcon typeId="condition" />          the If / Else icon
//   <AppIcon group="Logic" />               the icon for a group in the step list
// Shown inside a small rounded tile so logos and line icons line up.
export default function AppIcon({ provider, typeId, group, size = 18, tile = true, muted = false, className = '' }) {
  const app = APPS[provider] ?? Object.values(APPS).find((a) => a.name === group)
  const Line = STEP_ICONS[typeId] ?? (typeId?.startsWith('trigger.') ? Play : null) ?? GROUP_ICONS[group] ?? Workflow
  const picture = app ? (
    <Logo app={app} size={size} />
  ) : (
    <Line size={size} strokeWidth={1.75} aria-hidden="true" className="text-ink" />
  )
  if (!tile) return <span className={`inline-flex ${muted ? 'opacity-50 grayscale' : ''} ${className}`}>{picture}</span>
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center rounded-md border border-line bg-card ${muted ? 'opacity-50 grayscale' : ''} ${className}`}
      style={{ width: size + 12, height: size + 12 }}
    >
      {picture}
    </span>
  )
}