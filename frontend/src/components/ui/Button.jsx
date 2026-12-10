// Buttons are "press" pieces: retro border and hard shadow in the mixed look.
//   primary   : Droplet blue, one per screen (the main action)
//   secondary : white with ink text
//   link      : plain blue text, for small actions like "Send the link again"
const VARIANTS = {
  primary:
    'press bg-accent text-white hover:bg-accent-hover active:bg-accent-pressed disabled:bg-accent/50 disabled:shadow-none',
  secondary: 'press bg-card text-ink hover:bg-mist disabled:text-ink-muted disabled:shadow-none',
  link: 'text-accent underline-offset-4 hover:underline disabled:text-ink-muted rounded-sm',
}

export default function Button({ children, variant = 'primary', loading = false, className = '', type = 'button', ...props }) {
  const sizing = variant === 'link' ? 'text-sm' : 'px-4 py-2 text-sm font-semibold'
  return (
    <button
      type={type}
      className={`${sizing} ${VARIANTS[variant]} cursor-pointer disabled:cursor-not-allowed ${className}`}
      disabled={loading || props.disabled}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading ? 'Please wait…' : children}
    </button>
  )
}