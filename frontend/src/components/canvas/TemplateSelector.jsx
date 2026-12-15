// "New workflow": start from a blank canvas or copy a template.
// Shown inline on the workflows home (no modal). Each template card shows the
// logos of the apps it uses, and the whole card is the button. Templates come from
// backend/app/templates/templates.json through GET /api/templates.
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Notice } from '@/components/ui'
import AppIcon from '@/components/common/AppIcon'
import { createFromTemplate, createWorkflow } from '@/services/workflowService'
import { appsInWords, listTemplates } from '@/services/templateService'

const CARD =
  'flex h-full w-full cursor-pointer flex-col gap-3 rounded-xl border border-line bg-card p-4 text-left shadow-xs transition hover:-translate-y-0.5 hover:border-accent hover:shadow-md focus-visible:outline-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0'

const appsOf = (t) => [...new Set((t.graph?.nodes ?? []).map((n) => n.provider).filter(Boolean))]

export default function TemplateSelector({ onCancel }) {
  const navigate = useNavigate()
  const [templates, setTemplates] = useState(null)
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    listTemplates().then(setTemplates).catch((e) => setError(e.message))
  }, [])

  async function start(templateId) {
    setBusy(templateId ?? 'blank')
    setError(null)
    try {
      const wf = templateId ? await createFromTemplate(templateId) : await createWorkflow({ title: 'Untitled automation' })
      navigate(`/workflows/${wf.workflow_id}`)
    } catch (e) {
      setError(e.message)
      setBusy(null)
    }
  }

  return (
    <section aria-label="Start a new workflow" className="space-y-4 rounded-xl border border-line bg-mist p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-ink">Start a new workflow</h2>
        <Button variant="link" onClick={onCancel}>Cancel</Button>
      </div>
      {error && <Notice tone="error">{error}</Notice>}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {templates === null && !error && <li className="p-4 text-sm text-ink-muted">Loading templates…</li>}
        {templates?.map((t) => {
          const apps = appsOf(t)
          return (
            <li key={t.template_id}>
              <button type="button" className={CARD} disabled={!!busy} onClick={() => start(t.template_id)}>
                <span className="flex gap-1.5">
                  {apps.length === 0 ? (
                    <AppIcon typeId="trigger.manual" size={18} />
                  ) : (
                    apps.map((p) => <AppIcon key={p} provider={p} size={18} />)
                  )}
                </span>
                <span className="flex-1">
                  <span className="block font-semibold text-ink">{t.name}</span>
                  <span className="mt-0.5 block text-sm text-ink-muted">{t.description}</span>
                </span>
                <span className="flex items-center justify-between text-xs">
                  <span className="text-ink-muted">{appsInWords(t)}</span>
                  <span className="font-semibold text-accent">{busy === t.template_id ? 'Opening…' : 'Use this'}</span>
                </span>
              </button>
            </li>
          )
        })}
        <li>
          <button type="button" className={`${CARD} border-dashed`} disabled={!!busy} onClick={() => start(null)}>
            <span className="flex-1">
              <span className="block font-semibold text-ink">Blank canvas</span>
              <span className="mt-0.5 block text-sm text-ink-muted">Add every step yourself.</span>
            </span>
            <span className="text-right text-xs font-semibold text-accent">{busy === 'blank' ? 'Opening…' : 'Start blank'}</span>
          </button>
        </li>
      </ul>
    </section>
  )
}