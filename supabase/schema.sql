-- 3D DOUR: shared apartment details and promoter access.
-- Run this file once in the Supabase SQL Editor.
create table if not exists public.promoter_admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

create table if not exists public.apartment_details (
  apartment_code text primary key,
  status text not null check (status in ('dispo', 'resa', 'vendu')),
  price numeric(14,2) check (price is null or price >= 0),
  currency text not null default 'DZD' check (char_length(currency) = 3),
  architecture_notes text not null default '',
  specific_info text not null default '',
  payment_methods jsonb not null default '[]'::jsonb check (jsonb_typeof(payment_methods) = 'array'),
  updated_at timestamptz not null default now()
);

alter table public.promoter_admins enable row level security;
alter table public.apartment_details enable row level security;

grant select on public.promoter_admins to authenticated;
grant select on public.apartment_details to anon, authenticated;
grant insert, update on public.apartment_details to authenticated;

drop policy if exists "Promoters can read their own access" on public.promoter_admins;
create policy "Promoters can read their own access"
  on public.promoter_admins for select to authenticated
  using (user_id = (select auth.uid()));

create schema if not exists private;
create or replace function private.is_promoter_admin()
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.promoter_admins
    where user_id = (select auth.uid())
  );
$$;
revoke all on function private.is_promoter_admin() from public;
grant usage on schema private to authenticated;
grant execute on function private.is_promoter_admin() to authenticated;

drop policy if exists "Anyone can read apartment details" on public.apartment_details;
create policy "Anyone can read apartment details"
  on public.apartment_details for select to anon, authenticated
  using (true);

drop policy if exists "Promoters can add apartment details" on public.apartment_details;
create policy "Promoters can add apartment details"
  on public.apartment_details for insert to authenticated
  with check ((select private.is_promoter_admin()));

drop policy if exists "Promoters can update apartment details" on public.apartment_details;
create policy "Promoters can update apartment details"
  on public.apartment_details for update to authenticated
  using ((select private.is_promoter_admin()))
  with check ((select private.is_promoter_admin()));

-- To authorize a promoter, create their user in Supabase Authentication first,
-- then insert that user's UUID into public.promoter_admins from the SQL Editor.
