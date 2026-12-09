create extension if not exists pgcrypto;
create extension if not exists vector with schema extensions;

create table public.documents (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null,
    storage_path text not null,
    page_count integer,
    status text not null default 'uploaded',
    created_at timestamptz not null default now()
);

create table public.document_chunks (
    id uuid primary key default gen_random_uuid(),
    document_id uuid not null references public.documents(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    page_number integer not null,
    chunk_index integer not null,
    content text not null,
    embedding extensions.vector(768),
    unique (document_id, chunk_index)
);

create index document_chunks_embedding_cosine_idx
    on public.document_chunks
    using hnsw (embedding extensions.vector_cosine_ops);

create index document_chunks_document_user_idx
    on public.document_chunks (document_id, user_id);

create table public.chat_sessions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text,
    created_at timestamptz not null default now()
);

create table public.chat_messages (
    id uuid primary key default gen_random_uuid(),
    session_id uuid not null references public.chat_sessions(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    role text not null,
    content text not null,
    citations_json jsonb not null default '[]'::jsonb,
    created_at timestamptz not null default now(),
    constraint chat_messages_role_check check (role in ('user', 'assistant', 'system'))
);

create index chat_messages_session_created_idx
    on public.chat_messages (session_id, created_at);

create table public.usage_limits (
    user_id uuid primary key references auth.users(id) on delete cascade,
    daily_questions_used integer not null default 0,
    monthly_uploads_used integer not null default 0,
    reset_date date not null default current_date,
    constraint usage_limits_daily_questions_used_check check (daily_questions_used >= 0),
    constraint usage_limits_monthly_uploads_used_check check (monthly_uploads_used >= 0)
);

alter table public.documents enable row level security;
alter table public.document_chunks enable row level security;
alter table public.chat_sessions enable row level security;
alter table public.chat_messages enable row level security;
alter table public.usage_limits enable row level security;

create policy "Users can view their documents"
    on public.documents for select
    using ((select auth.uid()) = user_id);

create policy "Users can insert their documents"
    on public.documents for insert
    with check ((select auth.uid()) = user_id);

create policy "Users can update their documents"
    on public.documents for update
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

create policy "Users can delete their documents"
    on public.documents for delete
    using ((select auth.uid()) = user_id);

create policy "Users can view their document chunks"
    on public.document_chunks for select
    using ((select auth.uid()) = user_id);

create policy "Users can insert their document chunks"
    on public.document_chunks for insert
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1
            from public.documents d
            where d.id = document_id
              and d.user_id = (select auth.uid())
        )
    );

create policy "Users can update their document chunks"
    on public.document_chunks for update
    using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1
            from public.documents d
            where d.id = document_id
              and d.user_id = (select auth.uid())
        )
    );

create policy "Users can delete their document chunks"
    on public.document_chunks for delete
    using ((select auth.uid()) = user_id);

create policy "Users can view their chat sessions"
    on public.chat_sessions for select
    using ((select auth.uid()) = user_id);

create policy "Users can insert their chat sessions"
    on public.chat_sessions for insert
    with check ((select auth.uid()) = user_id);

create policy "Users can update their chat sessions"
    on public.chat_sessions for update
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

create policy "Users can delete their chat sessions"
    on public.chat_sessions for delete
    using ((select auth.uid()) = user_id);

create policy "Users can view their chat messages"
    on public.chat_messages for select
    using ((select auth.uid()) = user_id);

create policy "Users can insert their chat messages"
    on public.chat_messages for insert
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1
            from public.chat_sessions s
            where s.id = session_id
              and s.user_id = (select auth.uid())
        )
    );

create policy "Users can update their chat messages"
    on public.chat_messages for update
    using ((select auth.uid()) = user_id)
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1
            from public.chat_sessions s
            where s.id = session_id
              and s.user_id = (select auth.uid())
        )
    );

create policy "Users can delete their chat messages"
    on public.chat_messages for delete
    using ((select auth.uid()) = user_id);

create policy "Users can view their usage limits"
    on public.usage_limits for select
    using ((select auth.uid()) = user_id);

create policy "Users can insert their usage limits"
    on public.usage_limits for insert
    with check ((select auth.uid()) = user_id);

create policy "Users can update their usage limits"
    on public.usage_limits for update
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

create policy "Users can delete their usage limits"
    on public.usage_limits for delete
    using ((select auth.uid()) = user_id);

create or replace function public.match_document_chunks(
    query_embedding extensions.vector(768),
    match_count integer default 10,
    filter_document_id uuid default null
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
security invoker
set search_path = public, extensions
as $$
    select
        c.id,
        c.document_id,
        c.user_id,
        c.page_number,
        c.chunk_index,
        c.content,
        1 - (c.embedding OPERATOR(extensions.<=>) query_embedding) as similarity
    from public.document_chunks c
    where c.user_id = (select auth.uid())
      and (filter_document_id is null or c.document_id = filter_document_id)
      and c.embedding is not null
    order by c.embedding OPERATOR(extensions.<=>) query_embedding
    limit greatest(match_count, 0);
$$;

grant execute on function public.match_document_chunks(extensions.vector(768), integer, uuid)
    to authenticated;
