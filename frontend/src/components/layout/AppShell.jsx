// Layout for every logged-in page: the top bar, then the page filling the rest of the screen.
import { Outlet } from 'react-router-dom'
import TopBar from '@/components/layout/TopBar'

export default function AppShell() {
  return (
    <div className="flex h-screen flex-col bg-paper">
      <TopBar />
      <div className="min-h-0 flex-1">
        <Outlet />
      </div>
    </div>
  )
}