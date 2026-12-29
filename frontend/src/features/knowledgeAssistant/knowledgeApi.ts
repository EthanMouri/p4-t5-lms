import api from "../../api/axios";

export interface LessonChoice { id: string; title: string; enabled: boolean }
export interface CourseChoice { id: number; title: string }
export interface Citation { document: string; document_id: string; version: number; page: number; chunk_id: string; course_id: number | null; lesson_id?: string | null }
export interface Answer { answer: string; grounded: boolean; sources: Citation[]; session_id: string; mode: string; kind?: "learning" | "study" | "schedule" | "restricted" | "unavailable" }
export interface DocumentInfo { id: string; name: string; course_id: number | null; version: number; state: string; model: string; chunk_count: number; lesson_id?: string | null; duplicate?: boolean }

export interface Message { question: string; response: Answer }
export interface ConversationSummary { id: string; title: string; updated: number }
export interface Conversation extends ConversationSummary { messages: Message[] }

export const knowledgeApi = {
  async askContextual(question: string, sessionId: string | null, courseId: number | null, lessonId: string | null) {
    return (await api.post<Answer>("/v1/ask", { question, session_id: sessionId, automatic: true,
      context_course_id: courseId, context_lesson_id: lessonId }, { timeout: 300000 })).data;
  },
  async conversations() { return (await api.get<ConversationSummary[]>("/v1/knowledge/conversations")).data; },
  async conversation(id: string) {
    return (await api.get<Conversation>(`/v1/knowledge/conversations/${encodeURIComponent(id)}`)).data;
  },
  async deleteConversation(id: string) { await api.delete(`/v1/knowledge/conversations/${encodeURIComponent(id)}`); },
  async courses() { return (await api.get<CourseChoice[]>("/v1/knowledge/courses")).data; },
  async lessons(courseId: number) { return (await api.get<LessonChoice[]>(`/v1/knowledge/courses/${courseId}/lessons`)).data; },
  async preference(courseId: number, lessonId: string) {
    return (await api.get<{enabled: boolean}>(`/v1/knowledge/courses/${courseId}/lessons/${encodeURIComponent(lessonId)}/indexing`)).data;
  },
  async setPreference(courseId: number, lessonId: string, enabled: boolean) {
    return (await api.put<{enabled: boolean}>(`/v1/knowledge/courses/${courseId}/lessons/${encodeURIComponent(lessonId)}/indexing`, { enabled })).data;
  },
  async syncLesson(courseId: number, lessonId: string) {
    return (await api.post<DocumentInfo | null>(`/v1/knowledge/courses/${courseId}/lessons/${encodeURIComponent(lessonId)}/sync`, undefined, { timeout: 300000 })).data;
  },
  async importLesson(courseId: number, lessonId: string) { return (await api.post<DocumentInfo>("/v1/knowledge/import-lesson", { course_id: courseId, lesson_id: lessonId, approved: true }, { timeout: 300000 })).data; },
  async ask(question: string, courseId: number | null, sessionId: string | null) {
    return (await api.post<Answer>("/v1/ask", { question, course_id: courseId, session_id: sessionId }, { timeout: 300000 })).data;
  },
  async documents(courseId: number | null) {
    return (await api.get<DocumentInfo[]>("/v1/documents", { params: { course_id: courseId } })).data;
  },
  async upload(file: File, courseId: number | null) {
    const body = new FormData();
    body.append("file", file);
    body.append("approved", "true");
    if (courseId !== null) body.append("course_id", String(courseId));
    return (await api.post<DocumentInfo>("/v1/documents", body, { headers: { "Content-Type": "multipart/form-data" }, timeout: 300000 })).data;
  },
  async source(citation: Citation) {
    return (await api.get<{ text: string }>(`/v1/documents/${encodeURIComponent(citation.document_id)}/source/${encodeURIComponent(citation.chunk_id)}`)).data.text;
  },
  async reindex(id: string) { await api.post("/v1/reindex", { document_ids: [id] }, { timeout: 300000 }); },
  async remove(id: string) { await api.delete(`/v1/documents/${encodeURIComponent(id)}`); },
};

export function errorMessage(error: unknown): string {
  const status = (error as { response?: { status?: number } } | null)?.response?.status;
  switch (status) {
    case 401: return "Your login expired. Please sign in again.";
    case 403: return "You are not allowed to perform this operation.";
    case 404: return "The source or conversation is no longer available. Start a new conversation if needed.";
    case 413: return "That file is too large (maximum 5 MB).";
    case 415: return "That document format is unsupported or unreadable.";
    case 429: return "Too many requests. Try again shortly.";
    case 503: return "The local assistant or a required service is unavailable. Check that Project 4 and its selected model are running.";
    default: return "Unable to complete the request. Try again.";
  }
}
