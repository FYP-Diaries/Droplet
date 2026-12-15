// A small live demo for the landing page (demo-eve F5).
// It plays on a 10 second loop:
//   1. "When I press Run" lights up, as if someone pressed Run.
//   2. A wire draws itself from that step to a Slack step.
//   3. A dot runs along the wire, and the Slack step gets a green tick.
//   4. A drop falls, splashes, and the Slack message lands in the channel.
// It is one SVG, so it scales down on a phone. The motion is CSS (demo-* in index.css).
// It is a picture only; nothing here talks to Slack.
import { APPS } from '@/lib/apps'

const WIRE = 'M182 78 C 210 78 192 162 220 162'
const DROP = 'M12 2.2c-.3.7-6.4 7.4-6.4 12.1a6.4 6.4 0 0 0 12.8 0C18.4 9.6 12.3 2.9 12 2.2z'

function StepBox({ x, y, w, stripe, title, sub, children, className = '' }) {
  return (
    <g transform={`translate(${x} ${y})`} className={className}>
      <rect width={w} height="60" rx="10" fill="var(--color-card)" stroke="var(--color-line)" />
      <rect width="5" height="60" rx="2.5" fill={stripe} />
      {children}
      <text x="46" y="27" fontSize="12.5" fontWeight="600" fill="var(--color-ink)">{title}</text>
      <text x="46" y="44" fontSize="10.5" fill="var(--color-ink-muted)">{sub}</text>
    </g>
  )
}

export default function DemoCanvas() {
  return (
    <svg viewBox="0 0 544 230" className="h-auto w-full" role="img" aria-label="A trigger step wires itself to a Slack step, and a message lands in a Slack channel.">
      <defs>
        <pattern id="demo-dots" width="16" height="16" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="1" fill="var(--color-line)" />
        </pattern>
        <radialGradient id="demo-drop-fill" cx="38%" cy="62%" r="72%">
          <stop offset="0%" stopColor="#cdeaff" />
          <stop offset="40%" stopColor="#6dbbf0" />
          <stop offset="100%" stopColor="#0f4c8c" />
        </radialGradient>
      </defs>
      <rect width="544" height="230" fill="url(#demo-dots)" />

      {/* The wire, and the dot that runs along it. */}
      <path d={WIRE} pathLength="1" className="demo-wire" fill="none" stroke="var(--color-accent)" strokeWidth="2.5" strokeLinecap="round" />
      <circle r="5" className="demo-pulse" fill="var(--color-accent)" style={{ offsetPath: `path('${WIRE}')` }} />

      {/* Step 1: the trigger. */}
      <StepBox x={12} y={48} w={170} stripe="var(--color-kind-trigger)" title="When I press Run" sub="Start">
        <rect className="demo-press" width="170" height="60" rx="10" fill="none" stroke="var(--color-accent)" strokeWidth="2.5" />
        <circle cx="26" cy="30" r="13" fill="var(--color-mist)" />
        <path d="M22 24 L32 30 L22 36 Z" fill="var(--color-accent)" />
      </StepBox>

      {/* Step 2: Slack. */}
      <StepBox x={220} y={132} w={168} stripe="var(--color-kind-action)" title="Send a message" sub="Slack · #team-updates">
        <rect className="demo-active" width="168" height="60" rx="10" fill="none" stroke="var(--color-success)" strokeWidth="2.5" />
        <g transform="translate(15 19) scale(0.95)">
          <path d={APPS.slack.path} fill={APPS.slack.color} />
        </g>
        <g transform="translate(154 -2)">
          <g className="demo-check">
            <circle r="10" fill="var(--color-success)" />
            <path d="M-4.5 0 L-1.2 3.4 L4.8 -3.2" fill="none" stroke="white" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        </g>
      </StepBox>

      {/* Where the message lands: rings, the falling drop, then the message. */}
      <g transform="translate(468 118)">
        <ellipse className="demo-ring" rx="80" ry="26" fill="none" stroke="var(--color-accent)" strokeWidth="1.5" />
        <ellipse className="demo-ring demo-ring-late" rx="80" ry="26" fill="none" stroke="var(--color-accent)" strokeWidth="1.2" />
        <g className="demo-drop">
          <path d={DROP} transform="translate(-9 -22) scale(0.75)" fill="url(#demo-drop-fill)" />
        </g>
      </g>
      <g className="demo-message" transform="translate(404 42)">
        <rect width="128" height="150" rx="10" fill="var(--color-card)" stroke="var(--color-line)" />
        <text x="12" y="20" fontSize="11" fontWeight="700" fill="var(--color-ink)"># team-updates</text>
        <line x1="0" x2="128" y1="30" y2="30" stroke="var(--color-line)" />
        <rect x="12" y="40" width="22" height="22" rx="5" fill="var(--color-mist)" />
        <path d={DROP} transform="translate(14.5 41.5) scale(0.72)" fill="url(#demo-drop-fill)" />
        <text x="40" y="50" fontSize="11" fontWeight="700" fill="var(--color-ink)">Droplet</text>
        <text x="40" y="62" fontSize="9" fill="var(--color-ink-muted)">9:00 AM</text>
        <text x="12" y="84" fontSize="10.5" fill="var(--color-ink)">Good morning team!</text>
        <text x="12" y="99" fontSize="10.5" fill="var(--color-ink)">Today's sales sheet</text>
        <text x="12" y="114" fontSize="10.5" fill="var(--color-ink)">is ready to view.</text>
        <rect x="12" y="124" width="58" height="16" rx="8" fill="var(--color-mist)" />
        <text x="21" y="135.5" fontSize="9" fill="var(--color-ink)">👍 3</text>
      </g>
    </svg>
  )
}