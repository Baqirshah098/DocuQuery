import type { ChatMessage, ChatSession } from "./types";

const API_URL = (process.env.NEXT_PUBLIC_API_URL || "https://backend-nine-kappa-11.vercel.app").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
    this.name = "ApiError";
  }
}

export async function authenticatedFetch(
  token: string,
  path: string,
  options: RequestInit = {},
): Promise<Response> {
  if (!token) {
    throw new ApiError("Your session is missing. Please sign in again.", 401);
  }

  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new ApiError(`Could not reach the API at ${API_URL}. Check that the backend is running and CORS is configured.`, 0);
  }

  if (response.status === 401) {
    throw new ApiError("Your session expired. Please sign in again.", 401);
  }
  return response;
}

export async function getSessions(token: string): Promise<ChatSession[]> {
  const response = await authenticatedFetch(token, "/api/chat/sessions");
  if (!response.ok) throw new ApiError(await responseDetail(response, "Could not load chat history"), response.status);
  return response.json();
}

export async function getMessages(token: string, sessionId: string): Promise<ChatMessage[]> {
  const response = await authenticatedFetch(token, `/api/chat/sessions/${sessionId}/messages`);
  if (!response.ok) throw new ApiError(await responseDetail(response, "Could not load messages"), response.status);
  return response.json();
}

export async function deleteDocument(token: string, documentId: string): Promise<void> {
  const response = await authenticatedFetch(token, `/api/documents/${documentId}`, { method: "DELETE" });
  if (!response.ok) throw new ApiError(await responseDetail(response, "Could not remove this document"), response.status);
}

export async function askQuestion(token: string, question: string, documentId: string | null, sessionId: string | null) {
  const response = await authenticatedFetch(token, "/api/chat/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, document_id: documentId, session_id: sessionId }),
  });
  if (!response.ok) {
    throw new ApiError(await responseDetail(response, "Could not answer your question"), response.status);
  }
  return response.json() as Promise<{ session_id: string; answer: string; citations: ChatMessage["citations"] }>;
}

async function responseDetail(response: Response, fallback: string): Promise<string> {
  const body = await response.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : fallback;
}
