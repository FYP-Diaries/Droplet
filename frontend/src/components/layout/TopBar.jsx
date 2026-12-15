// The bar across the top of every logged-in screen: the Droplet mark and name,
// three tabs (Home, Workflows, Run history), and the account menu on the right.
// Deep pine background (the 30% colour). The mark and name open the landing page
// from anywhere, as the lead asked. The active tab gets a light tint and an underline.
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Wordmark } from '@/components/brand/DropletMark'
import { useAuth } from '@/context/AuthContext'

const TABS = [
  ['/home', 'Home'],
  ['/workflows', 'Workflows'],
  ['/runs', 'Run history'],
]

// A round button with the account's initial. It opens a small panel with the
// email address and Log out. Escape or a click outside closes it.
function AccountMenu() {
  const { user, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  const email = user?.email ?? ''
  const initial = (email.trim()[0] ?? '?').toUpperCase()

  useEffect(() => {
    if (!open) return
    const onClick = (e) => box.current && !box.current.contains(e.target) && setOpen(false)
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <div ref={box} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="true"
        aria-expanded={open}
        aria-label="Your account"
        className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-full bg-white/15 text-sm font-semibold text-white ring-1 ring-white/25 transition-colors hover:bg-white/25"
      >
        {initial}
      </button>
      {open && (
        <div className="fade-in absolute right-0 z-50 mt-2 w-64 rounded-lg border border-line bg-card p-1 text-ink shadow-[var(--shadow-lift)]">
          <div className="px-3 py-2">
            <p className="text-xs text-ink-muted">Logged in as</p>
            <p className="truncate text-sm font-semibold" title={email}>{email}</p>
          </div>
          <div className="my-1 border-t border-line" />
          <button
            type="button"
            onClick={signOut}
            className="w-full cursor-pointer rounded-md px-3 py-2 text-left text-sm hover:bg-mist/60"
          >
            Log out
          </button>
        </div>
      )}
    </div>
  )
}

export default function TopBar() {
  return (
    <header className="relative z-40 flex h-14 shrink-0 items-center justify-between bg-ink px-6 text-white">
      <div className="flex h-full items-center gap-8">
        <Link to="/" title="About Droplet" className="rounded-md text-white transition-opacity hover:opacity-85">
          <Wordmark light />
        </Link>
        <nav aria-label="Main" className="flex h-full items-center gap-1 text-sm">
          {TABS.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/home'}
              className={({ isActive }) =>
                `rounded-md px-3 py-1.5 transition-colors ${
                  isActive
                    ? 'bg-white/12 font-semibold text-white shadow-[inset_0_-2px_0_var(--sun)]'
                    : 'text-white/70 hover:bg-white/8 hover:text-white'
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
      <AccountMenu />
    </header>
  )
}