-- 002: the schema the backend actually uses (app/store_pg.py).
--
-- Replaces the 001 DRAFT, which assumed Supabase Auth. The app signs people in itself
-- (email + password, Google, guests), so accounts live in app.users.
-- Everything is in its own "app" schema: Supabase's public Data API doesn't expose it,
-- and only the backend (connecting as the database owner) can read or write it.
--
-- Run with:  python scripts/migrate.py        (applies every migration not applied yet)
-- or paste this file into the Supabase SQL editor once.

create schema if not exists app;

create table if not exists app.users (
  id               uuid primary key,
  email            text unique,                 -- lower case; null for guests
  is_guest         boolean not null default false,
  password_salt    bytea,
  password_hash    bytea,                       -- PBKDF2-SHA256; null = Google-only account or guest
  google_sub       text unique,
  role             text not null default 'gardener' check (role in ('gardener', 'admin')),
  email_reminders  boolean not null default true,
  garden           jsonb not null default '{}'::jsonb,   -- theme, ground, decorations, name
  created_at       timestamptz not null default now(),
  last_emailed_at  timestamptz,
  check (is_guest or email is not null)
);

create table if not exists app.sessions (
  token_hash  bytea primary key,                -- SHA-256 of the token; the token itself is never stored
  user_id     uuid not null references app.users (id) on delete cascade,
  created_at  timestamptz not null default now(),
  expires_at  timestamptz not null
);
create index if not exists sessions_user on app.sessions (user_id);
create index if not exists sessions_expiry on app.sessions (expires_at);

create table if not exists app.plants (
  id                uuid primary key,
  user_id           uuid not null references app.users (id) on delete cascade,
  name              text not null check (char_length(btrim(name)) between 1 and 60),
  crop              text not null,
  planter           text not null default 'terracotta',
  position          integer not null default 0,  -- order in the garden
  created_at        timestamptz not null default now(),
  last_reminded_at  timestamptz
);
create index if not exists plants_user on app.plants (user_id, position);

create table if not exists app.scans (
  id           uuid primary key,
  user_id      uuid not null references app.users (id) on delete cascade,
  plant_id     uuid references app.plants (id) on delete set null,
  crop         text not null,
  status       text not null,
  result       jsonb not null,                  -- the full ScanResult the API returns
  photo_paths  text[] not null default '{}',    -- keys in the photo store (Supabase Storage bucket)
  created_at   timestamptz not null
);
create index if not exists scans_user on app.scans (user_id, created_at desc);
create index if not exists scans_plant on app.scans (plant_id, created_at desc);

-- Used when photos are kept in the database instead of Supabase Storage (PHOTO_STORE=database).
create table if not exists app.photos (
  path  text primary key,
  data  bytea not null
);

create table if not exists app.reports (
  id             bigint generated always as identity primary key,
  user_id        uuid not null references app.users (id) on delete cascade,
  scan_id        uuid references app.scans (id) on delete set null,
  crop           text not null,
  label          text not null,
  postal_prefix  text not null check (postal_prefix ~ '^[A-Z][0-9][A-Z]$'),  -- never more than 3 characters
  reported_on    date not null
);
create index if not exists reports_recent on app.reports (reported_on);

create table if not exists app.requests (
  id          uuid primary key,
  user_id     uuid references app.users (id) on delete set null,
  kind        text not null,
  name        text not null check (char_length(name) <= 120),
  source      text not null,
  scan_id     uuid,
  created_at  timestamptz not null default now()
);

create table if not exists app.alerts (
  id             uuid primary key,
  crop           text not null,
  label          text not null,
  postal_prefix  text not null,
  users          integer not null,
  first_report   date not null,
  last_report    date not null,
  status         text not null check (status in ('pending', 'approved', 'dismissed')),
  created_at     timestamptz not null default now()
);

create table if not exists app.treatment_changes (
  id          bigint generated always as identity primary key,
  label       text not null,
  version     integer not null,
  entry       jsonb not null,                   -- summary + steps after the change
  changed_by  text not null,
  changed_at  timestamptz not null
);

create table if not exists app.notifications (
  id          uuid primary key,
  user_id     uuid not null references app.users (id) on delete cascade,
  plant_id    uuid references app.plants (id) on delete cascade,
  kind        text not null,
  title       text not null,
  body        text not null,
  link        text,
  created_at  timestamptz not null default now(),
  read_at     timestamptz
);
create index if not exists notifications_user on app.notifications (user_id, created_at desc);

-- Defence in depth on Supabase: turn on row level security with no policies, so the
-- anon/authenticated API roles can never read these tables even if the schema were exposed.
-- The backend connects as the table owner, which RLS doesn't apply to.
do $$
declare t text;
begin
  foreach t in array array['users', 'sessions', 'plants', 'scans', 'photos', 'reports', 'requests', 'alerts',
                           'treatment_changes', 'notifications'] loop
    execute format('alter table app.%I enable row level security', t);
  end loop;
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on schema app from anon, authenticated;
  end if;
end $$;
