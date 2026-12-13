// Run history (Module IX). Runs are read straight from Supabase: Row Level
// Security returns only the user's own runs, and the browser can never write them.
import { api } from '@/services/api'
import { supabase } from '@/lib/supabase'

const LIST_COLUMNS = 'log_id,workflow_id,workflow_title,status,trigger_type,duration_ms,error_category,error_summary,queued_at,started_at,finished_at'
const DETAIL_COLUMNS = `${LIST_COLUMNS},node_results,graph_snapshot`

export const RUN_FINISHED = ['success', 'failed', 'cancelled', 'timed_out']

export async function listRuns({ workflowId, limit = 100 } = {}) {
  let query = supabase.from('execution_logs').select(LIST_COLUMNS).order('queued_at', { ascending: false }).limit(limit)
  if (workflowId) query = query.eq('workflow_id', workflowId)
  const { data, error } = await query
  if (error) throw new Error('Droplet could not load your runs. Try again in a moment.')
  return data
}

export async function getRunDetails(logId) {
  const { data, error } = await supabase.from('execution_logs').select(DETAIL_COLUMNS).eq('log_id', logId).maybeSingle()
  if (error) throw new Error('Droplet could not load this run. Try again in a moment.')
  if (!data) throw new Error('This run was not found. It may have been removed with its workflow.')
  return data
}

// Plain titles and next steps for each error category (backend error_catalogue.py).
let catalogue = null
export function getErrorCatalogue() {
  if (!catalogue)
    catalogue = api('/api/error-catalogue').catch(() => {
      catalogue = null
      return {}
    })
  return catalogue
}