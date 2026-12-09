create or replace function public.increment_monthly_uploads(p_user_id uuid, p_limit integer)
returns integer
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
    current_usage integer;
    new_usage integer;
begin
    insert into public.usage_limits (user_id, monthly_uploads_used)
    values (p_user_id, 0)
    on conflict (user_id) do nothing;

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

create or replace function public.increment_daily_questions(p_user_id uuid, p_limit integer)
returns integer
language plpgsql
security definer
set search_path = public, extensions
AS $$
declare
    current_usage integer;
    today date := current_date;
    new_usage integer;
begin
    insert into public.usage_limits (user_id, reset_date, daily_questions_used)
    values (p_user_id, today, 0)
    on conflict (user_id) do nothing;

    update public.usage_limits
    set daily_questions_used = 0,
        reset_date = today
    where user_id = p_user_id
      and reset_date < today;

    select daily_questions_used
    into current_usage
    from public.usage_limits
    where user_id = p_user_id
    for update;

    if current_usage >= p_limit then
        raise exception 'Daily question limit reached';
    end if;

    update public.usage_limits
    set daily_questions_used = daily_questions_used + 1
    where user_id = p_user_id
    returning daily_questions_used into new_usage;

    return new_usage;
end;
$$;

revoke all on function public.increment_daily_questions(uuid, integer) from public;
grant execute on function public.increment_daily_questions(uuid, integer) to service_role;

create or replace function public.match_document_chunks(
    query_embedding extensions.vector(768),
    match_count integer default 10,
    filter_document_id uuid default null,
    p_user_id uuid default null
)
returns table (
    id uuid,
    document_id uuid,
    user_id uuid,
    page_number integer,
    chunk_index integer,
    content text,
    similarity double precision
)
language sql
stable
security definer
set search_path = public, extensions
AS $$
    select
        c.id,
        c.document_id,
        c.user_id,
        c.page_number,
        c.chunk_index,
        c.content,
        1 - (c.embedding OPERATOR(extensions.<=>) query_embedding) as similarity
    from public.document_chunks c
    where c.user_id = p_user_id
      and (filter_document_id is null or c.document_id = filter_document_id)
      and c.embedding is not null
    order by c.embedding OPERATOR(extensions.<=>) query_embedding
    limit greatest(match_count, 0);
$$;

revoke all on function public.match_document_chunks(extensions.vector(768), integer, uuid, uuid) from public;
grant execute on function public.match_document_chunks(extensions.vector(768), integer, uuid, uuid) to service_role;
