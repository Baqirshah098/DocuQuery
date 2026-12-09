# AI Document Q&A App — Copilot Instructions

## Scope and change discipline

1. Keep changes strictly scoped to the requested files and features. Do not refactor unrelated code.
2. Do not implement full feature behavior unless explicitly requested. Existing implementation work should remain focused and incremental.
3. After creating or editing files, list the exact file paths changed and provide a brief verification checklist.

## Technology baseline

- Frontend: Next.js App Router, TypeScript, and Tailwind CSS.
- Backend: FastAPI on Python 3.11+, with async endpoints and Pydantic v2 schemas.
- Database/auth/storage: Supabase Postgres, pgvector, Supabase Auth, and Supabase Storage.
- LLM and embeddings: provider-agnostic interfaces selected through environment variables, with a low-cost/free-tier provider as the default when available.

## Security and ownership

1. Enforce `user_id` ownership on every query and mutation involving documents, document chunks, chat sessions, chat messages, and usage counters.
2. Authenticate users at the backend boundary and derive ownership from the authenticated subject; do not accept an untrusted caller-provided `user_id` as authority.
3. Use Supabase Row Level Security and backend authorization checks as defense in depth.
4. Use environment variables for all secrets and credentials. Never hardcode API keys or Supabase service keys.
5. Never return `document_id`, `page_number`, or `snippet` citation data that did not come from an actually retrieved chunk.
6. Do not invent or extrapolate page numbers. Citations must use the exact chunk metadata and be structured as `document_id`, `page_number`, and `snippet`.

## Retrieval and answer grounding

- Page-level PDF extraction must preserve and associate each text chunk with a source page number.
- Retrieved context should be filtered by both authenticated `user_id` and `document_id` when answering about a document.
- Responses must distinguish grounded evidence from unsupported conclusions and must not fabricate citations.

## Usage limits

- Store and update daily and monthly usage counters with ownership enforced by `user_id`.
- Apply limits atomically and consistently in the authenticated backend path.

## Code conventions

- Prefer small interfaces and explicit schemas.
- Keep provider configuration and secrets outside application source code.
- Preserve clear boundaries among API routes, schemas, core configuration, and services.
- Add tests for ownership, citation grounding, authentication, and usage-limit behavior before broad feature expansion.
