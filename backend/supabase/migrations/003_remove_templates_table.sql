-- =====================================================================
-- Droplet: templates move out of the database (Baseline v1, Section 4)
--
-- Templates are a JSON file in the repo (backend/app/templates/templates.json),
-- not a table. "Create from template" copies a template's graph into a
-- new workflow and stores its id in workflows.source_template_id (text,
-- no foreign key, because the template lives in the file).
--
-- Safety: if the old templates table still holds rows, this stops and
-- changes nothing, so you can copy them out first (Table Editor, Export
-- to CSV) and send them over to be moved into the JSON file.
-- =====================================================================

begin;

do $$
declare
  v_rows bigint;
begin
  if to_regclass('public.templates') is not null then
    execute 'select count(*) from public.templates' into v_rows;
    if v_rows > 0 then
      raise exception 'templates table still has % row(s). Export them first, then delete them and run this again.', v_rows;
    end if;
  end if;
end;
$$;

drop table if exists public.templates;

comment on column public.workflows.source_template_id is
  'id of the template in backend/app/templates/templates.json this workflow was created from; null for blank canvas';

commit;
