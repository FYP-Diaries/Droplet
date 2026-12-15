// The Droplet mark: a blue water drop with soft shading and a highlight.
// It stands in until the final icon is chosen (UI direction v2 leaves the icon
// for later), so it lives in one file.
//   <DropletMark />                 shaded blue drop, 24px
//   <DropletMark size={20} light /> the same drop, a little brighter, for the deep pine top bar and panels
import { useId } from 'react'

const DROP = 'M12 2.2c-.3.7-6.4 7.4-6.4 12.1a6.4 6.4 0 0 0 12.8 0C18.4 9.6 12.3 2.9 12 2.2z'

export default function DropletMark({ size = 24, light = false, className = '' }) {
  const id = useId().replace(/:/g, '')
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" className={`shrink-0 ${className}`}>
      <defs>
        <radialGradient id={`${id}-body`} cx="38%" cy="62%" r="72%">
          <stop offset="0%" stopColor={light ? '#e8f6ff' : '#cdeaff'} />
          <stop offset="35%" stopColor={light ? '#8fd0f7' : '#6dbbf0'} />
          <stop offset="75%" stopColor={light ? '#3b94dc' : '#2a7fca'} />
          <stop offset="100%" stopColor={light ? '#1d64ab' : '#0f4c8c'} />
        </radialGradient>
      </defs>
      <path d={DROP} fill={`url(#${id}-body)`} />
      <ellipse cx="9.6" cy="13.2" rx="1.1" ry="2.3" fill="#ffffff" opacity="0.65" transform="rotate(-20 9.6 13.2)" />
    </svg>
  )
}

// The mark and the word "Droplet" together, as used in the top bar, the
// landing page and the login side panel.
export function Wordmark({ light = false, size = 22, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <DropletMark size={size} light={light} />
      <span className="font-heading text-xl tracking-tight">Droplet</span>
    </span>
  )
}