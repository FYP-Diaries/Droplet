-- 009: Run history says what started each run, in words.
-- trigger_type stays (manual, schedule or app); trigger_label is the same in
-- words, set by the backend when a run is queued: "Run by hand",
-- "Every day at 09:00", "New row in a sheet", "Ticket created (Demo University Portal)".
-- Older runs keep null, and Run history falls back to trigger_type for them.
-- Safe to run more than once.

alter table public.execution_logs
  add column if not exists trigger_label text;