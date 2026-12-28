// Where Trello sends the user after "Allow". Trello puts the token in the
// address's #fragment (it never reaches a server log), and the sign-in check
// in ?state=. This page hands both to the backend, then goes back with the
// same ?connected= / ?error= message the other apps use.
import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { finishTrello } from '@/services/connectionService'

export default function TrelloReturn() {
  const navigate = useNavigate()
  const sent = useRef(false) // React's dev mode runs effects twice; post once

  useEffect(() => {
    if (sent.current) return
    sent.current = true
    const token = new URLSearchParams(window.location.hash.slice(1)).get('token')
    const state = new URLSearchParams(window.location.search).get('state')
    window.history.replaceState(null, '', window.location.pathname) // drop the token from the address bar
    if (!token || !state) {
      navigate(`/apps?${new URLSearchParams({ error: "Trello didn't finish the sign-in. Try connecting again." })}`, { replace: true })
      return
    }
    finishTrello(state, token)
      .then((res) => navigate(`${res.return_to || '/apps'}?connected=trello`, { replace: true }))
      .catch((e) => navigate(`/apps?${new URLSearchParams({ error: e.message })}`, { replace: true }))
  }, [navigate])

  return <p className="p-8 text-sm text-ink-muted">Finishing the Trello sign-in…</p>
}
