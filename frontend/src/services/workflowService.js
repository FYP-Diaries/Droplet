// Every backend call the canvas, the workflows home and the editor make.
// The backend checks the login on each call (Day 1), so no user id is sent.
import { api } from '@/services/api'
import { supabase } from '@/lib/supabase'

export const listWorkflows = () => api('/api/workflows')
export const getWorkflow = (id) => api(`/api/workflows/${id}`)
export const createWorkflow = (body) => api('/api/workflows', { method: 'POST', body })
export const deleteWorkflow = (id, keepHistory = true) =>
  api(`/api/workflows/${id}?keep_history=${keepHistory}`, { method: 'DELETE' })

// Saves the whole graph in one step (the save_workflow database function).
export const saveWorkflow = (id, { title, description, nodes, edges }) =>
  api(`/api/workflows/${id}`, { method: 'PUT', body: { title, description, nodes, edges } })

// Checks the Baseline 2.4 rules. Returns { is_valid, problems, node_validity }.
export const validateWorkflow = (id) => api(`/api/workflows/${id}/validate`, { method: 'POST' })

// Queues a manual run. Returns { log_id, status }.
export const runWorkflow = (id) => api(`/api/workflows/${id}/run`, { method: 'POST' })

// Switches a scheduled workflow on or off. Activate returns { is_active, next_run_at, summary }.
export const activateWorkflow = (id) => api(`/api/workflows/${id}/activate`, { method: 'POST' })
export const deactivateWorkflow = (id) => api(`/api/workflows/${id}/deactivate`, { method: 'POST' })

// choice: { custom_app_id } for a department template that uses the university portal.
export const createFromTemplate = (templateId, choice) =>
  api(`/api/templates/${templateId}/use`, { method: 'POST', ...(choice ? { body: choice } : {}) })

// Runs are read straight from Supabase: Row Level Security only returns the
// user's own runs, and the browser can read but never write them.
const RUN_COLUMNS =
  'log_id,workflow_id,workflow_title,status,trigger_type,trigger_label,duration_ms,error_category,error_summary,node_results,queued_at,started_at,finished_at'

export async function getRun(logId) {
  const { data, error } = await supabase.from('execution_logs').select(RUN_COLUMNS).eq('log_id', logId).single()
  if (error) throw new Error('We could not load this run.')
  return data
}

// The latest run of each workflow, for the "Last run" column on the workflows home.
export async function getLastRuns() {
  const { data, error } = await supabase
    .from('execution_logs')
    .select('workflow_id,status,queued_at')
    .order('queued_at', { ascending: false })
    .limit(200)
  if (error) return {}
  const latest = {}
  for (const run of data) if (run.workflow_id && !latest[run.workflow_id]) latest[run.workflow_id] = run
  return latest
}