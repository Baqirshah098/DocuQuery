export type DocumentRow = {
  id: string;
  title: string;
  status: "uploaded" | "processing" | "ready" | "failed";
  page_count: number | null;
  file_type?: "pdf" | "docx" | "xlsx" | "xls" | "csv" | "png" | "jpg" | "jpeg" | "webp" | null;
  mime_type?: string | null;
  created_at: string;
};

export type UsageRow = {
  daily_questions_used: number;
  monthly_uploads_used: number;
  reset_date: string;
};

export type Citation = {
  document_id: string;
  document_title: string;
  page_number: number;
  quote: string;
};

export type ChatSession = {
  id: string;
  title: string | null;
  created_at: string;
};

export type ChatMessage = {
  id: string;
  session_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  citations: Citation[];
  created_at: string;
};
