// The bar across the top of every logged-in screen: wordmark, two tabs, Log out.
// Ink background (the 30% colour); the active tab is underlined, not boxed.
import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'

const TABS = [
  ['/workflows', 'Workflows'],
  ['/runs', 'Run history'],
]

export default function TopBar() {
  const { signOut } = useAuth()
  return (
    <header className="flex h-14 shrink-0 items-center justify-between bg-ink px-6 text-white">
      <div className="flex items-center gap-10">
        <Link to="/workflows" className="text-lg font-semibold tracking-tight">Droplet</Link>
        <nav aria-label="Main" className="flex h-14 items-stretch gap-6 text-sm">
          {TABS.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center border-b-2 pt-0.5 ${isActive ? 'border-white font-semibold' : 'border-transparent text-white/75 hover:text-white'}`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
      <button type="button" onClick={signOut} className="cursor-pointer text-sm text-white/75 hover:text-white">
        Log out
      </button>
    </header>
  )
}