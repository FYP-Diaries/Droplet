// Developer-only page (shown only under `npm run dev`) to check the base pieces
// in each look: open /styleguide, /styleguide?style=retro or /styleguide?style=flat.
import { useState } from 'react'
import { Button, Notice, Panel, StatusLabel, TextField } from '@/components/ui'

const SWATCHES = [
  ['Paper', 'bg-paper'],
  ['Card', 'bg-card'],
  ['Line', 'bg-line'],
  ['Ink', 'bg-ink'],
  ['Muted ink', 'bg-ink-muted'],
  ['Mist', 'bg-mist'],
  ['Droplet blue', 'bg-accent'],
]
const KINDS = [
  ['Trigger', 'bg-kind-trigger'],
  ['Action', 'bg-kind-action'],
  ['AI agent', 'bg-kind-ai'],
  ['If / Else', 'bg-kind-condition'],
  ['Loop', 'bg-kind-loop'],
]

export default function StyleGuidePage() {
  const [value, setValue] = useState('')
  const mode = document.documentElement.dataset.style
  return (
    <main className="mx-auto max-w-4xl space-y-8 p-8">
      <header className="space-y-1">
        <h1 className="text-2xl">Droplet base pieces</h1>
        <p className="font-mono text-xs text-ink-muted">style mode: {mode}</p>
      </header>

      <Panel title="Colours">
        <div className="flex flex-wrap gap-4">
          {SWATCHES.map(([name, cls]) => (
            <div key={name} className="space-y-1 text-xs">
              <div className={`h-12 w-20 rounded-md border border-line ${cls}`} />
              <p>{name}</p>
            </div>
          ))}
        </div>
      </Panel>

      <Panel title="Type">
        <p className="text-2xl font-semibold">32 Heading</p>
        <p className="text-xl font-semibold">24 Heading</p>
        <p className="text-lg font-semibold">20 Heading</p>
        <p className="text-base">16 Body text reads like this, with a line height of 1.5.</p>
        <p className="text-sm text-ink-muted">14 Secondary text</p>
        <p className="font-mono text-xs uppercase tracking-wide">12 Mono label</p>
      </Panel>

      <Panel title="Buttons">
        <div className="flex flex-wrap items-center gap-4">
          <Button>Run workflow</Button>
          <Button variant="secondary">Save</Button>
          <Button disabled>Disabled</Button>
          <Button loading>Loading</Button>
          <Button variant="link">Send the link again</Button>
        </div>
      </Panel>

      <Panel title="Fields">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Channel name" hint="The Droplet app must be in this channel." value={value} onChange={(e) => setValue(e.target.value)} />
          <TextField label="Message" error="This is required." defaultValue="" />
        </div>
      </Panel>

      <Panel title="Status labels">
        <div className="flex flex-wrap gap-2">
          {['draft', 'configured', 'valid', 'active', 'queued', 'running', 'success', 'failed', 'cancelled', 'timed_out'].map((s) => (
            <StatusLabel key={s} status={s} />
          ))}
        </div>
      </Panel>

      <Panel title="Notices">
        <div className="space-y-2">
          <Notice>Droplet saves your work as you go.</Notice>
          <Notice tone="success">We sent a confirmation link. Check your inbox.</Notice>
          <Notice tone="error">That email and password do not match.</Notice>
        </div>
      </Panel>

      <Panel title="Node kind stripes (for Step 2)">
        <div className="flex flex-wrap gap-4">
          {KINDS.map(([name, cls]) => (
            <div key={name} className="press flex w-40 overflow-hidden bg-card">
              <span className={`w-1.5 ${cls}`} />
              <span className="px-3 py-2 text-sm">{name}</span>
            </div>
          ))}
        </div>
      </Panel>
    </main>
  )
}