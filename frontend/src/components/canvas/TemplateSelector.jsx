// "New workflow": start from a blank canvas or copy a template.
// Shown inline on the workflows home (no modal). Templates come from
// backend/app/templates/templates.json through GET /api/templates.
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button, Notice } from '@/components/ui'
import { createFromTemplate, createWorkflow } from '@/services/workflowService'
import { appsInWords, listTemplates } from '@/services/templateService'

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
    <section aria-label="Start a new workflow" className="hold space-y-4 bg-card p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-ink">Start a new workflow</h2>
        <Button variant="link" onClick={onCancel}>Cancel</Button>
      </div>
      {error && <Notice tone="error">{error}</Notice>}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <li className="press flex flex-col justify-between gap-3 bg-card p-4">
          <div>
            <p className="font-semibold text-ink">Blank canvas</p>
            <p className="text-sm text-ink-muted">Add every step yourself.</p>
          </div>
          <Button variant="secondary" loading={busy === 'blank'} disabled={!!busy} onClick={() => start(null)}>Start blank</Button>
        </li>
        {templates === null && !error && <li className="p-4 text-sm text-ink-muted">Loading templates…</li>}
        {templates?.map((t) => (
          <li key={t.template_id} className="press flex flex-col justify-between gap-3 bg-card p-4">
            <div>
              <p className="font-semibold text-ink">{t.name}</p>
              <p className="text-sm text-ink-muted">{t.description}</p>
              <p className="pt-1 font-mono text-xs text-ink-muted">{appsInWords(t)}</p>
            </div>
            <Button loading={busy === t.template_id} disabled={!!busy} onClick={() => start(t.template_id)}>Use this</Button>
          </li>
        ))}
      </ul>
    </section>
  )
}