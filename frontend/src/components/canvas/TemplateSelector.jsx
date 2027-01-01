// "New workflow": the Templates gallery. Start from a blank canvas or copy a
// template. Templates come from backend/app/templates/*.json through
// GET /api/templates and are grouped by category, with a row of category
// buttons to narrow the list. Each card shows the logos of the apps it uses,
// and the whole card is the button.
//
// Department templates (category "Education") use the user's university
// portal, connected on the Custom apps page. Choosing one asks which
// portal app to use when there is more than one, and points to Custom apps
// when there is none.
import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Building2 } from 'lucide-react'
import { Button, Notice } from '@/components/ui'
import AppIcon from '@/components/common/AppIcon'
import { listCustomApps } from '@/services/connectionService'
import { createFromTemplate, createWorkflow } from '@/services/workflowService'
import { appsInWords, listTemplates } from '@/services/templateService'

const CARD =
  'flex h-full w-full cursor-pointer flex-col gap-3 rounded-xl border border-line bg-card p-4 text-left shadow-xs transition hover:-translate-y-0.5 hover:border-accent hover:shadow-md focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0'
const CHIP = 'rounded-full border px-3 py-1 text-sm transition focus-visible:outline-2 focus-visible:outline-accent'

const appsOf = (t) => [...new Set((t.graph?.nodes ?? []).map((n) => n.provider).filter((p) => p && p !== 'portal'))]

function TemplateCard({ template: t, busy, onUse }) {
  const apps = appsOf(t)
  return (
    <button type="button" className={CARD} disabled={!!busy} onClick={() => onUse(t)}>
      <span className="flex gap-1.5">
        {t.needs_portal && (
          <span className="inline-flex h-[30px] w-[30px] items-center justify-center rounded-md border border-line bg-card" title="Your university portal">
            <Building2 size={18} strokeWidth={1.75} aria-hidden="true" className="text-ink" />
          </span>
        )}
        {apps.length === 0 && !t.needs_portal ? (
          <AppIcon typeId="trigger.manual" size={18} />
        ) : (
          apps.map((p) => <AppIcon key={p} provider={p} size={18} />)
        )}
      </span>
      <span className="flex-1">
        {t.department && <span className="block text-xs font-semibold uppercase tracking-wide text-accent">{t.department}</span>}
        <span className="block font-semibold text-ink">{t.name}</span>
        <span className="mt-0.5 block text-sm text-ink-muted">{t.description}</span>
      </span>
      <span className="flex items-center justify-between gap-2 text-xs">
        <span className="text-ink-muted">{appsInWords(t)}</span>
        <span className="shrink-0 font-semibold text-accent">{busy === t.template_id ? 'Opening…' : 'Use this'}</span>
      </span>
    </button>
  )
}

// Asks which portal app a department template should use.
function PortalPicker({ template, apps, busy, onPick, onCancel }) {
  const [appId, setAppId] = useState(apps[0]?.custom_app_id ?? '')
  return (
    <div className="space-y-3 rounded-xl border border-accent/30 bg-card p-4">
      <p className="text-sm text-ink">
        <span className="font-semibold">{template.name}</span> uses your university portal. Which app is it?
      </p>
      <select
        value={appId}
        onChange={(e) => setAppId(e.target.value)}
        className="w-full rounded-md border border-line bg-card px-3 py-2 text-sm text-ink"
        aria-label="Portal app"
      >
        {apps.map((a) => (
          <option key={a.custom_app_id} value={a.custom_app_id}>
            {a.name}
          </option>
        ))}
      </select>
      <div className="flex gap-3">
        <Button onClick={() => onPick(appId)} loading={busy === template.template_id}>
          Use this portal
        </Button>
        <Button variant="link" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  )
}

export default function TemplateSelector({ onCancel }) {
  const navigate = useNavigate()
  const [templates, setTemplates] = useState(null)
  const [category, setCategory] = useState('All')
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  const [noPortal, setNoPortal] = useState(false)
  const [picking, setPicking] = useState(null) // { template, apps }

  useEffect(() => {
    listTemplates().then(setTemplates).catch((e) => setError(e.message))
  }, [])

  // Categories in the order the templates come in.
  const categories = useMemo(() => [...new Set((templates ?? []).map((t) => t.category ?? 'Other'))], [templates])
  const shown = categories
    .filter((c) => category === 'All' || c === category)
    .map((c) => [c, templates.filter((t) => (t.category ?? 'Other') === c)])

  async function open(templateId, choice) {
    setBusy(templateId ?? 'blank')
    setError(null)
    try {
      const wf = templateId ? await createFromTemplate(templateId, choice) : await createWorkflow({ title: 'Untitled automation' })
      navigate(`/workflows/${wf.workflow_id}`)
    } catch (e) {
      setError(e.message)
      setBusy(null)
    }
  }

  async function use(template) {
    setNoPortal(false)
    setPicking(null)
    if (!template.needs_portal) return open(template.template_id)
    setBusy(template.template_id)
    try {
      const apps = await listCustomApps()
      setBusy(null)
      if (apps.length === 0) return setNoPortal(true)
      if (apps.length === 1) return open(template.template_id, { custom_app_id: apps[0].custom_app_id })
      setPicking({ template, apps })
    } catch (e) {
      setError(e.message)
      setBusy(null)
    }
  }

  return (
    <section aria-label="Templates" className="space-y-4 rounded-xl border border-line bg-mist p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-ink">Start a new workflow</h2>
        <Button variant="link" onClick={onCancel}>
          Cancel
        </Button>
      </div>

      {categories.length > 1 && (
        <div className="flex flex-wrap gap-2" role="group" aria-label="Show templates for">
          {['All', ...categories].map((c) => (
            <button
              key={c}
              type="button"
              aria-pressed={category === c}
              onClick={() => setCategory(c)}
              className={`${CHIP} ${category === c ? 'border-accent bg-accent text-paper' : 'border-line bg-card text-ink hover:border-accent'}`}
            >
              {c}
            </button>
          ))}
        </div>
      )}

      {error && <Notice tone="error">{error}</Notice>}
      {noPortal && (
        <Notice tone="info">
          This template uses your university portal, which isn't connected yet. Add it on the{' '}
          <Link to="/custom-apps" className="font-semibold underline">
            Custom apps page
          </Link>{' '}
          with its actions and events, then come back.
        </Notice>
      )}
      {picking && (
        <PortalPicker
          template={picking.template}
          apps={picking.apps}
          busy={busy}
          onPick={(appId) => open(picking.template.template_id, { custom_app_id: appId })}
          onCancel={() => setPicking(null)}
        />
      )}

      {templates === null && !error && <p className="p-4 text-sm text-ink-muted">Loading templates…</p>}

      {shown.map(([c, list]) => (
        <div key={c} className="space-y-2">
          <h3 className="text-sm font-semibold text-ink">{c}</h3>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {list.map((t) => (
              <li key={t.template_id}>
                <TemplateCard template={t} busy={busy} onUse={use} />
              </li>
            ))}
          </ul>
        </div>
      ))}

      {templates !== null && (
        <button type="button" className={`${CARD} max-w-sm border-dashed`} disabled={!!busy} onClick={() => open(null)}>
          <span className="flex-1">
            <span className="block font-semibold text-ink">Blank canvas</span>
            <span className="mt-0.5 block text-sm text-ink-muted">Add every step yourself.</span>
          </span>
          <span className="text-right text-xs font-semibold text-accent">{busy === 'blank' ? 'Opening…' : 'Start blank'}</span>
        </button>
      )}
    </section>
  )
}