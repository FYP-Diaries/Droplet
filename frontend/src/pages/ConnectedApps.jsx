// Connected apps (/apps): connect and disconnect your own accounts.
//
// Each app card comes from the backend (its manifest). Apps that share a
// sign-in, like the six Google apps, connect together: connecting Google
// Sheets also connects Drive. After a sign-in the app sends the user back
// here with ?connected=<sign-in> or ?error=<message>.
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Button, Notice } from '@/components/ui'
import AppIcon from '@/components/common/AppIcon'
import { loadApps } from '@/lib/apps'
import { connect, disconnect } from '@/services/connectionService'

function AppCard({ app, busy, onConnect, onDisconnect }) {
  const shared = app.sign_in !== app.id && app.sign_in_name !== app.name
  return (
    <li className={`flex flex-col gap-3 rounded-lg border px-4 py-3 ${app.live ? 'border-line bg-card' : 'border-dashed border-line'}`}>
      <div className="flex items-start gap-3">
        <AppIcon provider={app.id} size={20} muted={!app.live} />
        <div className="min-w-0 flex-1">
          <h3 className={`text-sm font-semibold ${app.live ? 'text-ink' : 'text-ink-muted'}`}>{app.name}</h3>
          <p className="text-xs text-ink-muted">{app.description}</p>
        </div>
      </div>
      {!app.live ? (
        <p className="text-xs text-ink-muted">Coming soon</p>
      ) : app.ready ? (
        <div className="space-y-1.5">
          {app.accounts.map((a) => (
            <div key={a.connection_id} className="flex items-center justify-between gap-2 text-xs">
              <span className={`flex min-w-0 items-center gap-1.5 ${a.status === 'connected' ? 'text-success' : 'text-error'}`}>
                <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${a.status === 'connected' ? 'bg-success' : 'bg-error'}`} aria-hidden="true" />
                <span className="truncate">
                  {a.account_label || 'Connected'}
                  {a.status !== 'connected' && ' (sign-in expired)'}
                </span>
              </span>
              <Button variant="link" disabled={busy} onClick={() => onDisconnect(a)}>
                Disconnect
              </Button>
            </div>
          ))}
          {shared && <p className="text-xs text-ink-muted">Through your {app.sign_in_name} account.</p>}
          <Button variant="link" disabled={busy} onClick={() => onConnect(app)}>
            Connect another account
          </Button>
        </div>
      ) : app.sign_in_ready ? (
        <Button variant="secondary" className="self-start" disabled={busy} onClick={() => onConnect(app)}>
          Connect {shared ? app.sign_in_name : app.name}
        </Button>
      ) : (
        <p className="text-xs text-ink-muted">{app.sign_in_name} sign-in isn't set up on this server yet.</p>
      )}
    </li>
  )
}

export default function ConnectedApps() {
  const [params, setParams] = useSearchParams()
  const [apps, setApps] = useState(null)
  const [busy, setBusy] = useState(false)
  // The app sends the user back here with ?connected= or ?error=.
  const [message, setMessage] = useState(() => {
    const error = params.get('error')
    if (error) return { tone: 'error', text: error }
    if (params.get('connected')) return { tone: 'success', text: 'Connected. Your steps can use this account now.' }
    return null
  })

  const refresh = () =>
    loadApps({ fresh: true })
      .then(setApps)
      .catch((e) => setMessage({ tone: 'error', text: e.message }))

  useEffect(() => {
    if (params.has('connected') || params.has('error')) setParams({}, { replace: true })
    refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const onConnect = async (app) => {
    setBusy(true)
    try {
      await connect(app.sign_in, '/apps')
    } catch (e) {
      setMessage({ tone: 'error', text: e.message })
      setBusy(false)
    }
  }

  const onDisconnect = async (account) => {
    setBusy(true)
    try {
      await disconnect(account.connection_id)
      setMessage({ tone: 'info', text: `Disconnected ${account.account_label || 'the account'}. Steps that used it need another account.` })
      await refresh()
    } catch (e) {
      setMessage({ tone: 'error', text: e.message })
    } finally {
      setBusy(false)
    }
  }

  // Apps you can use now come first, in each group and overall.
  const groups = {}
  const sorted = [...(apps ?? [])].sort((a, b) => Number(b.live) - Number(a.live))
  for (const app of sorted) (groups[app.category] ??= []).push(app)

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-5xl space-y-5 p-6">
        <div>
          <h1 className="text-2xl font-semibold text-ink">Connected apps</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Connect your own accounts so your workflows can use them. Droplet keeps your sign-in locked away and never shows it to anyone.
          </p>
        </div>
        {message && <Notice tone={message.tone}>{message.text}</Notice>}
        {apps === null ? (
          <p className="text-sm text-ink-muted">Loading…</p>
        ) : (
          Object.entries(groups).map(([category, list]) => (
            <section key={category} className="space-y-2">
              <h2 className="text-sm font-semibold text-ink-muted">{category}</h2>
              <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {list.map((app) => (
                  <AppCard key={app.id} app={app} busy={busy} onConnect={onConnect} onDisconnect={onDisconnect} />
                ))}
              </ul>
            </section>
          ))
        )}
      </div>
    </div>
  )
}