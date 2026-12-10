// Placeholder landing page after login. Ifra's dashboard list replaces the body.
import { useAuth } from '@/context/AuthContext'
import { Button } from '@/components/ui/form'

export default function HomePage() {
  const { user, signOut } = useAuth()
  const name = user?.user_metadata?.full_name || user?.email
  return (
    <main className="mx-auto max-w-3xl space-y-4 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Your automations</h1>
        <Button variant="ghost" onClick={signOut}>Log out</Button>
      </div>
      <p className="text-slate-600">Signed in as {name}.</p>
    </main>
  )
}