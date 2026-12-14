// The bar across the top of every logged-in screen: the Droplet mark and name, two tabs, Log out.
// Deep pine background (the 30% colour). The mark and name open the landing page from
// anywhere, as the lead asked. The active tab gets a light tint and a teal underline.
import { Link, NavLink } from 'react-router-dom'
import { Wordmark } from '@/components/brand/DropletMark'
import { useAuth } from '@/context/AuthContext'

const TABS = [
  ['/workflows', 'Workflows'],
  ['/runs', 'Run history'],
]

export default function TopBar() {
  const { signOut } = useAuth()
  return (
    <header className="flex h-14 shrink-0 items-center justify-between bg-ink px-6 text-white">
      <div className="flex h-full items-center gap-8">
        <Link to="/" title="About Droplet" className="rounded-md text-white transition-opacity hover:opacity-85">
          <Wordmark light />
        </Link>
        <nav aria-label="Main" className="flex h-full items-center gap-1 text-sm">
          {TABS.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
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
      <button type="button" onClick={signOut} className="cursor-pointer rounded-md px-3 py-1.5 text-sm text-white/70 transition-colors hover:bg-white/8 hover:text-white">
        Log out
      </button>
    </header>
  )
}