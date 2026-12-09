-- Migrate pgvector retrieval from 1536 to Gemini text-embedding-004's 768 dimensions.
-- Existing chunks cannot be reused across embedding models, so they are cleared
-- and marked for re-indexing on the next chat request.

create extension if not exists vector with schema extensions;

drop index if exists public.document_chunks_embedding_cosine_idx;

drop function if exists public.match_document_chunks(extensions.vector(1536), integer, uuid);
drop function if exists public.match_document_chunks(extensions.vector(1536), integer, uuid, uuid);
drop function if exists public.match_document_chunks(extensions.vector(768), integer, uuid, uuid);

truncate table public.document_chunks;

alter table public.document_chunks
    alter column embedding type extensions.vector(768)
    using null;

create index document_chunks_embedding_cosine_idx
    on public.document_chunks
    using hnsw (embedding extensions.vector_cosine_ops);

update public.documents
set status = 'processing'
where status = 'ready';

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
    where c.user_id = p_user_id
      and (filter_document_id is null or c.document_id = filter_document_id)
      and c.embedding is not null
    order by c.embedding OPERATOR(extensions.<=>) query_embedding
    limit greatest(match_count, 0);
$$;

revoke all on function public.match_document_chunks(extensions.vector(768), integer, uuid, uuid) from public;
grant execute on function public.match_document_chunks(extensions.vector(768), integer, uuid, uuid) to service_role;
