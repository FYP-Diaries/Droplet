// Layout for every logged-in page: the top bar, then the page filling the rest of the screen.
// It also names the browser tab after the page, so the pages themselves don't have to.
import { Outlet, useLocation } from 'react-router-dom'
import TopBar from '@/components/layout/TopBar'
import usePageTitle from '@/lib/usePageTitle'

function titleFor(path) {
  if (path === '/home') return 'Home'
  if (path === '/workflows') return 'Your workflows'
  if (path.startsWith('/workflows/')) return 'Editor'
  if (path === '/runs') return 'Run history'
  if (path.startsWith('/runs/')) return 'Run details'
  if (path === '/apps') return 'Connected apps'
  return null
}

export default function AppShell() {
  const { pathname } = useLocation()
  usePageTitle(titleFor(pathname))
  return (
    <div className="flex h-screen flex-col bg-paper">
      <TopBar />
      <div className="min-h-0 flex-1">
        <Outlet />
      </div>
    </div>
  )
}