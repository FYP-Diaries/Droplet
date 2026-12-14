// The Droplet mark: a plain teal drop. It stands in until the final icon is
// chosen (UI direction v2 leaves the icon for later), so it lives in one file.
//   <DropletMark />                 teal drop, 24px
//   <DropletMark size={20} light /> white drop, for the deep pine top bar and panels
export default function DropletMark({ size = 24, light = false, className = '' }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      aria-hidden="true"
      className={`shrink-0 ${className}`}
    >
      <path
        d="M12 2.5c-.3 0-.6.15-.8.4C9.3 5.4 5 11.1 5 14.6a7 7 0 0 0 14 0c0-3.5-4.3-9.2-6.2-11.7a1 1 0 0 0-.8-.4z"
        fill={light ? '#ffffff' : 'var(--accent, #1f6f68)'}
      />
      <path
        d="M9.2 15.2a3 3 0 0 0 2.6 2.6"
        fill="none"
        stroke={light ? 'var(--pine, #1e3d36)' : '#ffffff'}
        strokeWidth="1.4"
        strokeLinecap="round"
        opacity="0.7"
      />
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