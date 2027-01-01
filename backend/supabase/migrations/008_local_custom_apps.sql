-- 008: a custom app may also live on this computer (http://localhost or
-- http://127.0.0.1, any port), for a demo where the Demo University Portal
-- runs on the same machine as Droplet. Everything else must still be https.
-- The backend only accepts local addresses when ALLOW_LOCAL_CUSTOM_APPS=true,
-- so on the live server this changes nothing.
-- Safe to run more than once. Run after 007.

begin;

-- 005 created the check inline, so Postgres named it custom_apps_base_url_check.
alter table public.custom_apps drop constraint if exists custom_apps_base_url_check;

alter table public.custom_apps
  add constraint custom_apps_base_url_check check (
    base_url ~ '^https://'
    or base_url ~ '^http://(localhost|127\.0\.0\.1)(:[0-9]{1,5})?(/|$)'
  );

commit;