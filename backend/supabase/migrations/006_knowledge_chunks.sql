-- =====================================================================
-- Droplet 006: knowledge_chunks, the retrieval store (Module V, D-16, D-29)
--
-- Run once in the Supabase SQL editor, after 005.
--
-- Holds the short pieces of text the AI Agent step and the System
-- Onboarding SLM look up before they answer:
--   help        the help pages, one chunk per section
--   error       the error catalogue: what an error means and how to fix it
--   example     example workflows and templates, described in words
--   run         a summary of one of the user's own failed runs (private)
--
-- Embeddings: qwen3-embedding:0.6b through Ollama, 1024 numbers (D-29).
-- Shared chunks have no user_id and every logged-in user may read them;
-- "run" chunks carry their owner's user_id and only that user reads them.
-- The backend (service_role) writes every row.
-- =====================================================================

begin;

create extension if not exists vector with schema extensions;

create table if not exists public.knowledge_chunks (
  chunk_id     uuid primary key default gen_random_uuid(),
  source       text not null check (source in ('help', 'error', 'example', 'run')),
  -- Which app or page the chunk is about: 'gmail', 'schedule', 'general' ...
  topic        text not null default 'general',
  title        text not null,
  content      text not null check (char_length(content) between 1 and 4000),
  -- Where it came from (help page path, error category, log_id), for links.
  metadata     jsonb not null default '{}'::jsonb,
  user_id      uuid references auth.users (id) on delete cascade,
  embedding    extensions.vector(1024),
  -- The embedding model, so a new model can re-embed old rows.
  embed_model  text not null default 'qwen3-embedding:0.6b',
  -- Same text, same hash: re-indexing skips unchanged chunks.
  content_hash text not null,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  constraint knowledge_chunks_run_is_private check (source <> 'run' or user_id is not null),
  constraint knowledge_chunks_unique_text unique nulls not distinct (source, topic, content_hash, user_id)
);

create index if not exists knowledge_chunks_embedding_idx
  on public.knowledge_chunks
  using hnsw (embedding extensions.vector_cosine_ops);

create index if not exists knowledge_chunks_user_idx
  on public.knowledge_chunks (user_id) where user_id is not null;

drop trigger if exists knowledge_chunks_touch_updated_at on public.knowledge_chunks;
create trigger knowledge_chunks_touch_updated_at
  before update on public.knowledge_chunks
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------
-- match_knowledge: the closest chunks to a question, shared ones plus
-- the asking user's own. Called by the backend with the user's id.
-- ---------------------------------------------------------------------
create or replace function public.match_knowledge(
  p_embedding extensions.vector(1024),
  p_user_id   uuid,
  p_count     integer default 5,
  p_sources   text[] default null
)
returns table (chunk_id uuid, source text, topic text, title text, content text,
               metadata jsonb, similarity double precision)
language sql
stable
set search_path = public, extensions
as $$
  select k.chunk_id, k.source, k.topic, k.title, k.content, k.metadata,
         1 - (k.embedding <=> p_embedding) as similarity
  from public.knowledge_chunks k
  where k.embedding is not null
    and (k.user_id is null or k.user_id = p_user_id)
    and (p_sources is null or k.source = any (p_sources))
  order by k.embedding <=> p_embedding
  limit least(greatest(p_count, 1), 20);
$$;

-- ---------------------------------------------------------------------
-- RLS and grants (same pattern as 004)
-- ---------------------------------------------------------------------
alter table public.knowledge_chunks enable row level security;

drop policy if exists knowledge_chunks_read on public.knowledge_chunks;
create policy knowledge_chunks_read on public.knowledge_chunks
  for select to authenticated
  using (user_id is null or user_id = (select auth.uid()));

revoke all on public.knowledge_chunks from anon, authenticated;
grant select (chunk_id, source, topic, title, content, metadata, user_id, created_at)
  on public.knowledge_chunks to authenticated;
grant select, insert, update, delete on public.knowledge_chunks to service_role;

revoke all on function public.match_knowledge(extensions.vector, uuid, integer, text[]) from public, anon, authenticated;
grant execute on function public.match_knowledge(extensions.vector, uuid, integer, text[]) to service_role;

commit;
