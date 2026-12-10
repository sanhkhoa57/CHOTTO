-- CHOTTO license server: licenses (1 account = 1 bound machine) + payment orders.
-- Every write goes through the SECURITY DEFINER functions below, called by the
-- Edge Function with the service role. Clients may only read their own rows.

create table public.licenses (
  user_id             uuid primary key references auth.users (id) on delete cascade,
  email               text,
  tier                text not null default 'free' check (tier in ('free', 'pro', 'ultra')),
  expires_at          timestamptz,
  -- Pro picked for free in the Launcher; only counts while FREE_PLAN_SWITCH=1.
  free_pro            boolean not null default false,
  machine_id          text check (machine_id ~ '^[0-9a-f]{32}$'),
  device_name         text check (char_length(device_name) <= 48),
  bound_at            timestamptz,
  device_changes      integer not null default 0 check (device_changes >= 0),
  device_window_start timestamptz,
  created_at          timestamptz not null default now(),
  updated_at          timestamptz not null default now()
);

create table public.orders (
  id                uuid primary key default gen_random_uuid(),
  -- Kept (user_id = null) when the account is deleted: payment records stay.
  user_id           uuid references auth.users (id) on delete set null,
  provider          text not null check (provider in ('payos', 'lemonsqueezy')),
  provider_order_id text,
  tier              text not null check (tier in ('pro', 'ultra')),
  days              integer not null check (days between 1 and 366),
  amount            bigint check (amount is null or amount > 0),
  currency          text,
  status            text not null default 'pending'
                    check (status in ('pending', 'paid', 'held', 'cancelled', 'failed')),
  created_at        timestamptz not null default now(),
  paid_at           timestamptz,
  unique (provider, provider_order_id)
);
create index orders_user_id_idx on public.orders (user_id);

-- payOS needs a numeric orderCode (<= 2^53 - 1).
create sequence public.payos_order_code_seq start 100001;

alter table public.licenses enable row level security;
alter table public.orders enable row level security;
create policy licenses_select_own on public.licenses
  for select to authenticated using ((select auth.uid()) = user_id);
create policy orders_select_own on public.orders
  for select to authenticated using ((select auth.uid()) = user_id);

-- ---------------------------------------------------------------------------

create function public.tier_rank(p_tier text) returns integer
language sql immutable set search_path = '' as $$
  select case p_tier when 'ultra' then 2 when 'pro' then 1 else 0 end
$$;

-- Returns the user's license row, creating a 'free' one if missing.
create function public.license_get(p_uid uuid, p_email text) returns public.licenses
language plpgsql security definer set search_path = '' as $$
declare
  lic public.licenses;
begin
  insert into public.licenses (user_id, email) values (p_uid, p_email)
  on conflict (user_id) do nothing;
  select * into lic from public.licenses where user_id = p_uid;
  if p_email is not null and lic.email is distinct from p_email then
    update public.licenses set email = p_email, updated_at = now()
     where user_id = p_uid returning * into lic;
  end if;
  return lic;
end
$$;

create function public.license_set_free_pro(p_uid uuid, p_email text, p_on boolean)
returns public.licenses
language plpgsql security definer set search_path = '' as $$
declare
  lic public.licenses;
begin
  perform public.license_get(p_uid, p_email);
  update public.licenses set free_pro = p_on, updated_at = now()
   where user_id = p_uid returning * into lic;
  return lic;
end
$$;

-- Binds p_mid to the account unless another machine holds it.
-- One UPDATE with the condition in WHERE: of two concurrent calls with
-- different machines, the second re-checks the row after the first commits
-- and gets 'conflict'.
create function public.license_bind(p_uid uuid, p_email text, p_mid text, p_name text)
returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  lic public.licenses;
begin
  perform public.license_get(p_uid, p_email);
  update public.licenses
     set machine_id  = p_mid,
         device_name = p_name,
         bound_at    = case when machine_id = p_mid then bound_at else now() end,
         updated_at  = now()
   where user_id = p_uid and (machine_id is null or machine_id = p_mid)
  returning * into lic;
  if found then
    return jsonb_build_object('status', 'ok', 'license', to_jsonb(lic));
  end if;
  select * into lic from public.licenses where user_id = p_uid;
  return jsonb_build_object('status', 'conflict', 'license', to_jsonb(lic));
end
$$;

-- Unbinds the machine. p_mid (optional) must match the bound machine, so a
-- stale screen cannot unbind a newer device. At most p_max removals per
-- p_window_days (p_max <= 0 = unlimited).
create function public.license_remove(p_uid uuid, p_mid text, p_max integer, p_window_days integer)
returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  lic public.licenses;
  win timestamptz;
  used integer;
begin
  perform public.license_get(p_uid, null);
  select * into lic from public.licenses where user_id = p_uid for update;
  if lic.machine_id is null then
    return jsonb_build_object('status', 'none', 'license', to_jsonb(lic));
  end if;
  if p_mid is not null and p_mid <> lic.machine_id then
    return jsonb_build_object('status', 'mismatch', 'license', to_jsonb(lic));
  end if;
  if lic.device_window_start is null
     or lic.device_window_start <= now() - make_interval(days => p_window_days) then
    win := now();
    used := 0;
  else
    win := lic.device_window_start;
    used := lic.device_changes;
  end if;
  if p_max > 0 and used >= p_max then
    return jsonb_build_object(
      'status', 'limited',
      'retry_at', win + make_interval(days => p_window_days),
      'license', to_jsonb(lic));
  end if;
  update public.licenses
     set machine_id = null, device_name = null, bound_at = null,
         device_changes = used + 1, device_window_start = win, updated_at = now()
   where user_id = p_uid
  returning * into lic;
  return jsonb_build_object('status', 'removed', 'license', to_jsonb(lic));
end
$$;

create function public.order_create(
  p_uid uuid, p_provider text, p_tier text, p_days integer, p_amount bigint, p_currency text)
returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  o public.orders;
begin
  insert into public.orders (user_id, provider, provider_order_id, tier, days, amount, currency)
  values (
    p_uid, p_provider,
    case when p_provider = 'payos' then nextval('public.payos_order_code_seq')::text end,
    p_tier, p_days, p_amount, p_currency)
  returning * into o;
  return jsonb_build_object('id', o.id, 'provider_order_id', o.provider_order_id);
end
$$;

-- Applies a verified payment exactly once per provider payment.
-- Finds the order by our id (Lemon Squeezy custom data) or by the provider's
-- reference (payOS orderCode). p_provider_ref identifies the PAYMENT: a reused
-- Lemon Squeezy checkout can be paid again with a new reference; that payment
-- gets its own order row (unique (provider, provider_order_id)) and applies too.
-- p_amount / p_currency / p_tier: null = do not check.
-- Returns: applied | duplicate | unknown | amount_mismatch | tier_mismatch
--          | orphan | held
-- 'held' = paid for a LOWER tier while a higher one is active: nothing is
-- applied (no free upgrade of the extra days); handle by hand (refund/convert).
create function public.order_mark_paid(
  p_provider text, p_order_id uuid, p_provider_ref text,
  p_amount bigint, p_currency text, p_tier text)
returns text
language plpgsql security definer set search_path = '' as $$
declare
  o public.orders;
  target uuid;
  lic public.licenses;
  active boolean;
begin
  if p_order_id is not null then
    select * into o from public.orders
     where id = p_order_id and provider = p_provider for update;
  elsif p_provider_ref is not null then
    select * into o from public.orders
     where provider = p_provider and provider_order_id = p_provider_ref for update;
  end if;
  if o.id is null then
    return 'unknown';
  end if;
  if p_provider_ref is not null and exists (
    select 1 from public.orders
     where provider = p_provider and provider_order_id = p_provider_ref
       and status in ('paid', 'held')) then
    return 'duplicate';
  end if;
  if o.status = 'failed' then
    return 'unknown';
  end if;
  if (p_amount is not null and p_amount is distinct from o.amount)
     or (p_currency is not null and o.currency is not null
         and upper(p_currency) <> upper(o.currency)) then
    if o.status = 'pending' then
      update public.orders set status = 'failed' where id = o.id;
    end if;
    return 'amount_mismatch';
  end if;
  if p_tier is not null and p_tier <> o.tier then
    if o.status = 'pending' then
      update public.orders set status = 'failed' where id = o.id;
    end if;
    return 'tier_mismatch';
  end if;

  if o.status in ('paid', 'held') then
    if p_provider_ref is null then
      return 'duplicate';
    end if;
    -- Second payment through the same checkout: record it as its own order.
    insert into public.orders (user_id, provider, provider_order_id, tier, days, amount, currency)
    values (o.user_id, o.provider, p_provider_ref, o.tier, o.days, o.amount, o.currency)
    returning id into target;
  else
    target := o.id;
    update public.orders
       set provider_order_id = coalesce(provider_order_id, p_provider_ref)
     where id = o.id;
  end if;

  if o.user_id is null then
    update public.orders set status = 'paid', paid_at = now() where id = target;
    return 'orphan';
  end if;

  perform public.license_get(o.user_id, null);
  select * into lic from public.licenses where user_id = o.user_id for update;
  active := lic.tier <> 'free' and lic.expires_at is not null and lic.expires_at > now();
  if active and public.tier_rank(lic.tier) > public.tier_rank(o.tier) then
    update public.orders set status = 'held', paid_at = now() where id = target;
    return 'held';
  end if;
  update public.orders set status = 'paid', paid_at = now() where id = target;
  update public.licenses
     set tier = o.tier,
         -- Same tier still running: extend it. Upgrade or lapsed: start now.
         expires_at = case when active and lic.tier = o.tier
                           then lic.expires_at else now() end
                      + make_interval(days => o.days),
         updated_at = now()
   where user_id = o.user_id;
  return 'applied';
end
$$;

-- Every new Google account gets a free license row.
create function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.licenses (user_id, email) values (new.id, new.email)
  on conflict (user_id) do nothing;
  return new;
end
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Only the service role (the Edge Function) may call the write functions.
revoke execute on function public.license_get(uuid, text) from public, anon, authenticated;
revoke execute on function public.license_set_free_pro(uuid, text, boolean) from public, anon, authenticated;
revoke execute on function public.license_bind(uuid, text, text, text) from public, anon, authenticated;
revoke execute on function public.license_remove(uuid, text, integer, integer) from public, anon, authenticated;
revoke execute on function public.order_create(uuid, text, text, integer, bigint, text) from public, anon, authenticated;
revoke execute on function public.order_mark_paid(text, uuid, text, bigint, text, text) from public, anon, authenticated;
revoke execute on function public.handle_new_user() from public, anon, authenticated;
grant execute on function public.license_get(uuid, text) to service_role;
grant execute on function public.license_set_free_pro(uuid, text, boolean) to service_role;
grant execute on function public.license_bind(uuid, text, text, text) to service_role;
grant execute on function public.license_remove(uuid, text, integer, integer) to service_role;
grant execute on function public.order_create(uuid, text, text, integer, bigint, text) to service_role;
grant execute on function public.order_mark_paid(text, uuid, text, bigint, text, text) to service_role;
