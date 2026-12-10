// Frame for the login, sign-up and reset screens: the wordmark, then one card.
// Until the logo exists, the wordmark is the word "Droplet" in the heading font.
import { Link } from 'react-router-dom'

export default function AuthCard({ title, subtitle, children, footer }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-paper px-4 py-12">
      <Link to="/" className="mb-8 text-xl font-semibold tracking-tight text-ink">
        Droplet
      </Link>
      <div className="hold w-full max-w-sm space-y-6 bg-card p-8">
        <div className="space-y-2">
          <h1 className="text-xl text-ink">{title}</h1>
          {subtitle && <p className="text-sm text-ink-muted">{subtitle}</p>}
        </div>
        {children}
      </div>
      {footer && <div className="mt-6 text-sm text-ink-muted">{footer}</div>}
    </main>
  )
}