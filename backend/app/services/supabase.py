from typing import Any

import httpx

from app.core.config import Settings


class SupabaseService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.headers = {
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "Content-Type": "application/json",
        }
        self.rest = settings.supabase_url.rstrip("/") + "/rest/v1"
        self.storage = settings.supabase_url.rstrip("/") + "/storage/v1"

    async def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        async with httpx.AsyncClient(timeout=60) as client:
            return await client.request(method, url, headers=self.headers, **kwargs)

    async def get_usage(self, user_id: str) -> dict[str, Any] | None:
        response = await self._request(
            "GET",
            f"{self.rest}/usage_limits",
            params={"user_id": f"eq.{user_id}", "select": "monthly_uploads_used,daily_questions_used,reset_date"},
        )
        response.raise_for_status()
        rows = response.json()
        return rows[0] if rows else None

    async def increment_usage(self, user_id: str, limit: int) -> None:
        response = await self._request(
            "POST",
            f"{self.rest}/rpc/increment_monthly_uploads",
            json={"p_user_id": user_id, "p_limit": limit},
        )
        response.raise_for_status()

    async def increment_daily_question_usage(self, user_id: str, limit: int) -> None:
        response = await self._request(
            "POST",
            f"{self.rest}/rpc/increment_daily_questions",
            json={"p_user_id": user_id, "p_limit": limit},
        )
        if response.status_code == 400:
            raise httpx.HTTPStatusError(
                "Daily question limit reached",
                request=response.request,
                response=response,
            )
        response.raise_for_status()

    async def upload_file(self, storage_path: str, content: bytes, content_type: str = "application/octet-stream") -> None:
        url = f"{self.storage}/object/{self.settings.supabase_storage_bucket}/{storage_path}"
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                url,
                headers={**self.headers, "Content-Type": content_type, "x-upsert": "false"},
                content=content,
            )
        response.raise_for_status()

    async def ensure_storage_bucket(self) -> None:
        bucket = self.settings.supabase_storage_bucket
        headers = {"apikey": self.settings.supabase_service_role_key, "Authorization": f"Bearer {self.settings.supabase_service_role_key}"}
        async with httpx.AsyncClient(timeout=60) as client:
            existing = await client.get(f"{self.storage}/bucket/{bucket}", headers=headers)
            if existing.status_code == 200:
                return
            if existing.status_code not in {404, 400}:
                existing.raise_for_status()
            created = await client.post(f"{self.storage}/bucket", headers=headers, json={"id": bucket, "name": bucket, "public": False})
            if created.status_code not in {200, 201, 409}:
                created.raise_for_status()

    async def download_file(self, storage_path: str) -> bytes:
        url = f"{self.storage}/object/{self.settings.supabase_storage_bucket}/{storage_path}"
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get(
                url,
                headers={"apikey": self.settings.supabase_service_role_key, "Authorization": f"Bearer {self.settings.supabase_service_role_key}"},
            )
        response.raise_for_status()
        return response.content

    async def delete_file(self, storage_path: str) -> None:
        url = f"{self.storage}/object/{self.settings.supabase_storage_bucket}/{storage_path}"
        response = await self._request("DELETE", url)
        response.raise_for_status()

    async def insert_document(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {**self.headers, "Prefer": "return=representation"}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{self.rest}/documents", headers=headers, json=payload)
        response.raise_for_status()
        return response.json()[0]

    async def update_document(self, document_id: str, payload: dict[str, Any], user_id: str | None = None) -> None:
        params: dict[str, str] = {"id": f"eq.{document_id}"}
        if user_id:
            params["user_id"] = f"eq.{user_id}"
        headers = {**self.headers, "Prefer": "return=minimal"}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.patch(
                f"{self.rest}/documents", headers=headers,
                params=params, json=payload,
            )
        response.raise_for_status()

    async def insert_chunks(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        headers = {**self.headers, "Prefer": "return=minimal"}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{self.rest}/document_chunks", headers=headers, json=rows)
        response.raise_for_status()

    async def delete_document(self, document_id: str, user_id: str | None = None) -> None:
        params: dict[str, str] = {"id": f"eq.{document_id}"}
        if user_id:
            params["user_id"] = f"eq.{user_id}"
        await self._request("DELETE", f"{self.rest}/documents", params=params)

    async def get_owned_documents(self, user_id: str) -> list[dict[str, Any]]:
        response = await self._request(
            "GET",
            f"{self.rest}/documents",
            params={"user_id": f"eq.{user_id}", "select": "id,user_id,title,storage_path,status,file_type"},
        )
        response.raise_for_status()
        return response.json()

    async def require_owned_document(self, document_id: str, user_id: str) -> dict[str, Any]:
        response = await self._request(
            "GET",
            f"{self.rest}/documents",
            params={"id": f"eq.{document_id}", "user_id": f"eq.{user_id}", "select": "id,user_id,title,storage_path"},
        )
        response.raise_for_status()
        rows = response.json()
        if not rows:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Document not found")
        return rows[0]

    async def match_document_chunks(
        self,
        user_id: str,
        query_embedding: list[float],
        document_id: str | None = None,
        match_count: int = 10,
    ) -> list[dict[str, Any]]:
        embedding = "[" + ",".join(format(value, ".9g") for value in query_embedding) + "]"
        response = await self._request(
            "POST",
            f"{self.rest}/rpc/match_document_chunks",
            json={
                "query_embedding": embedding,
                "match_count": match_count,
                "filter_document_id": document_id,
                "p_user_id": user_id,
            },
        )
        response.raise_for_status()
        return response.json()

    async def get_document_titles(
        self, document_ids: list[str], user_id: str
    ) -> dict[str, str]:
        if not document_ids:
            return {}
        response = await self._request(
            "GET",
            f"{self.rest}/documents",
            params={
                "id": f"in.({','.join(document_ids)})",
                "user_id": f"eq.{user_id}",
                "select": "id,title",
            },
        )
        response.raise_for_status()
        return {str(row["id"]): str(row["title"]) for row in response.json()}

    async def insert_chat_session(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {**self.headers, "Prefer": "return=representation"}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{self.rest}/chat_sessions", headers=headers, json=payload)
        response.raise_for_status()
        return response.json()[0]

    async def require_owned_session(self, session_id: str, user_id: str) -> dict[str, Any]:
        response = await self._request(
            "GET",
            f"{self.rest}/chat_sessions",
            params={"id": f"eq.{session_id}", "user_id": f"eq.{user_id}", "select": "id,user_id,title,created_at"},
        )
        response.raise_for_status()
        rows = response.json()
        if not rows:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Chat session not found")
        return rows[0]

    async def insert_chat_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {**self.headers, "Prefer": "return=representation"}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{self.rest}/chat_messages", headers=headers, json=payload)
        response.raise_for_status()
        return response.json()[0]

    async def list_chat_sessions(self, user_id: str) -> list[dict[str, Any]]:
        response = await self._request(
            "GET",
            f"{self.rest}/chat_sessions",
            params={"user_id": f"eq.{user_id}", "select": "id,title,created_at", "order": "created_at.desc"},
        )
        response.raise_for_status()
        return response.json()

    async def list_chat_messages(self, session_id: str, user_id: str) -> list[dict[str, Any]]:
        response = await self._request(
            "GET",
            f"{self.rest}/chat_messages",
            params={
                "session_id": f"eq.{session_id}",
                "user_id": f"eq.{user_id}",
                "select": "id,session_id,user_id,role,content,citations_json,created_at",
                "order": "created_at.asc",
            },
        )
        response.raise_for_status()
        return response.json()

    async def get_document_chunks(
        self,
        user_id: str,
        document_id: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        params: dict[str, str] = {
            "user_id": f"eq.{user_id}",
            "select": "id,document_id,user_id,page_number,chunk_index,content",
            "order": "document_id.asc,chunk_index.asc",
            "limit": str(limit),
        }
        if document_id:
            params["document_id"] = f"eq.{document_id}"
        response = await self._request("GET", f"{self.rest}/document_chunks", params=params)
        response.raise_for_status()
        return response.json()
