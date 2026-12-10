// Placeholder landing page after login. Ifra's dashboard list replaces the body.
import { useAuth } from '@/context/AuthContext'
import { Button } from '@/components/ui'

export default function HomePage() {
  const { user, signOut } = useAuth()
  const name = user?.user_metadata?.full_name || user?.email
  return (
    <main className="mx-auto max-w-3xl space-y-4 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-xl text-ink">Your automations</h1>
        <Button variant="link" onClick={signOut}>Log out</Button>
      </div>
      <p className="text-ink-muted">Signed in as {name}.</p>
    </main>
  )
}