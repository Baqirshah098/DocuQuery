alter table public.documents
    add column if not exists file_type text,
    add column if not exists mime_type text;

alter table public.usage_limits
    add column if not exists monthly_reset_date date;

create or replace function public.increment_monthly_uploads(p_user_id uuid, p_limit integer)
returns integer
language plpgsql
security definer
set search_path = ''
AS $$
declare
    current_usage integer;
    new_usage integer;
    first_day date := date_trunc('month', current_date)::date;
begin
    insert into public.usage_limits (user_id, monthly_uploads_used, monthly_reset_date)
    values (p_user_id, 0, first_day)
    on conflict (user_id) do nothing;

    update public.usage_limits
    set monthly_uploads_used = 0,
        monthly_reset_date = first_day
    where user_id = p_user_id
      and (monthly_reset_date is null or monthly_reset_date < first_day);

    select monthly_uploads_used
    into current_usage
    from public.usage_limits
    where user_id = p_user_id
    for update;

    if current_usage >= p_limit then
        raise exception 'Monthly upload limit reached';
    end if;

    update public.usage_limits
    set monthly_uploads_used = monthly_uploads_used + 1
    where user_id = p_user_id
    returning monthly_uploads_used into new_usage;

    return new_usage;
end;
$$;

revoke all on function public.increment_monthly_uploads(uuid, integer) from public;
grant execute on function public.increment_monthly_uploads(uuid, integer) to service_role;
