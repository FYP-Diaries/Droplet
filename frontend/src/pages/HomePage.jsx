// Placeholder for the workflows home. Ifra's Dashboard (the plain workflow list) replaces it.
import { Link } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'

export default function HomePage() {
  const { user } = useAuth()
  const name = user?.user_metadata?.full_name || user?.email
  return (
    <div className="mx-auto max-w-4xl space-y-4 p-8">
      <h1 className="text-xl">Your workflows</h1>
      <p className="text-ink-muted">Signed in as {name}.</p>
      <Link to="/workflows/new" className="font-semibold text-accent hover:underline">Open the editor frame</Link>
    </div>
  )
}