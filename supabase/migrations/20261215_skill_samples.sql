-- Run once in this project's Supabase SQL Editor. Existing sign data is untouched.
begin;
create table if not exists public.skill_samples (
  id uuid primary key default gen_random_uuid(),
  participant_id text not null check (participant_id ~ '^[a-zA-Z0-9_-]{2,40}$'),
  session_id text not null,
  label text not null check (label in ('올리기', '내리기', '찌르기', '배기')),
  sample_rate_hz integer not null default 20 check (sample_rate_hz = 20),
  sequence_length integer not null default 40 check (sequence_length = 40),
  feature_names jsonb not null,
  sequence jsonb not null check (jsonb_typeof(sequence) = 'array' and jsonb_array_length(sequence) = 40),
  firmware_version text not null default 'unknown',
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
  created_at timestamptz not null default now()
);
create index if not exists skill_samples_training_idx
  on public.skill_samples (status, label, created_at);
alter table public.skill_samples enable row level security;
revoke all on table public.skill_samples from anon, authenticated;
grant usage on schema public to service_role;
grant select, insert, update on table public.skill_samples to service_role;
comment on table public.skill_samples is 'Two-player skill game: 올리기, 내리기, 찌르기, 배기. Separate from glove_samples.';
notify pgrst, 'reload schema';
commit;
