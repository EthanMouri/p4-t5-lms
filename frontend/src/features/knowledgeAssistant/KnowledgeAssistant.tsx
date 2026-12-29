import { useEffect, useRef, useState, type FormEvent } from "react";
import { LuHistory, LuPlus, LuTrash2 } from "react-icons/lu";
import FormattedAnswer from "./FormattedAnswer";
import { useAuth } from "../../hooks/useAuth";
import { errorMessage, knowledgeApi, type Message, type ConversationSummary, type Citation, type CourseChoice, type DocumentInfo, type LessonChoice } from "./knowledgeApi";

function groupedSources(sources: Citation[]) {
  const pages = new Map<string, Citation[]>();
  for (const citation of sources) {
    const key = JSON.stringify([citation.document_id, citation.version, citation.page, citation.course_id]);
    const existing = pages.get(key);
    if (existing) existing.push(citation);
    else pages.set(key, [citation]);
  }
  return Array.from(pages.values());
}

export default function KnowledgeAssistant({ initialCourseId = null, initialLessonId = null }: { initialCourseId?: number | null; initialLessonId?: string | null }) {
  const { user } = useAuth();
  const [courseId, setCourseId] = useState<number | null>(null);
  const [courses, setCourses] = useState<CourseChoice[]>([]);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [session, setSession] = useState<string | null>(null);
  const [history, setHistory] = useState<ConversationSummary[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const conversationRef = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [lessons, setLessons] = useState<LessonChoice[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [approved, setApproved] = useState(false);
  const [source, setSource] = useState<{ caption: string; text: string; lessonPath?: string } | null>(null);
  const manager = user?.role === "ADMIN" || user?.role === "TEACHER";
  const canManage = user?.role === "ADMIN" || (user?.role === "TEACHER" && courseId !== null);

  useEffect(() => {
    let active = true;
    knowledgeApi.courses().then(items => { if (active) {
      setCourses(items);
      if (items.some(item => item.id === initialCourseId)) setCourseId(initialCourseId);
    } })
      .catch(error => { if (active) setError(errorMessage(error)); });
    return () => { active = false; };
  }, [initialCourseId]);
  useEffect(() => {
    let active = true;
    knowledgeApi.conversations().then(items => { if (active) setHistory(items); })
      .catch(error => { if (active) setError(errorMessage(error)); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    conversationRef.current?.scrollTo?.({ top: conversationRef.current.scrollHeight, behavior: "instant" });
  }, [messages]);
  useEffect(() => {
    let active = true;
    knowledgeApi.documents(courseId).then(items => { if (active) setDocuments(items); })
      .catch(error => { if (active) setError(errorMessage(error)); });
    return () => { active = false; };
  }, [courseId]);

  useEffect(() => {
    let active = true;
    setLessons([]);
    if (canManage && courseId !== null) {
      knowledgeApi.lessons(courseId).then(items => { if (active) setLessons(items); })
        .catch(error => { if (active) setError(errorMessage(error)); });
    }
    return () => { active = false; };
  }, [canManage, courseId]);

  function reset() {
    setMessages([]); setSession(null); setSource(null); setError(""); setNotice(""); setQuestion(""); setShowHistory(false);
  }

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }

  async function openConversation(id: string) {
    await run(async () => {
      const result = await knowledgeApi.conversation(id);
      setMessages(result.messages); setSession(id); setQuestion(""); setSource(null); setShowHistory(false);
    });
  }

  async function deleteConversation(id: string) {
    await run(async () => {
      await knowledgeApi.deleteConversation(id);
      setHistory(previous => previous.filter(chat => chat.id !== id));
      if (session === id) reset();
    });
  }

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const current = question.trim();
    if (!current || busy) return;
    await run(async () => {
      const response = await knowledgeApi.askContextual(current, session, initialCourseId, initialLessonId);
      setMessages(previous => [...previous, { question: current, response }]);
      setSession(response.session_id); setQuestion("");
      setHistory(await knowledgeApi.conversations());
    });
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || !approved || busy) return;
    const form = event.currentTarget;
    await run(async () => {
      const result = await knowledgeApi.upload(file, courseId);
      setNotice(result.duplicate ? "This document is already indexed." : "Document indexed.");
      form.reset(); setFile(null); setApproved(false);
      setDocuments(await knowledgeApi.documents(courseId));
    });
  }

  async function changeLesson(lesson: LessonChoice, enabled: boolean) {
    if (courseId === null) return;
    await run(async () => {
      await knowledgeApi.setPreference(courseId, lesson.id, enabled);
      setLessons(previous => previous.map(item => item.id === lesson.id ? { ...item, enabled } : item));
      if (enabled) await knowledgeApi.syncLesson(courseId, lesson.id);
      // Remove old conversation/citation content after changing access to a lesson.
      reset();
      setNotice(enabled ? "Lesson enabled for the assistant." : "Lesson excluded from the assistant.");
      setDocuments(await knowledgeApi.documents(courseId));
    });
  }

  async function openSource(citations: Citation[]) {
    const citation = citations[0];
    await run(async () => setSource({ caption: `${citation.document} · Page ${citation.page}`, text: (await Promise.all(citations.map(part => knowledgeApi.source(part)))).join("\n\n---\n\n"), lessonPath: citation.lesson_id && citation.course_id !== null ? `/dashboard/courses/${citation.course_id}/lessons/${encodeURIComponent(citation.lesson_id)}` : undefined }));
  }

  async function changeDocument(document: DocumentInfo, action: "reindex" | "remove") {
    await run(async () => {
      if (action === "remove") await knowledgeApi.remove(document.id);
      else await knowledgeApi.reindex(document.id);
      setNotice(action === "remove" ? "Document removed." : "Document reindexed.");
      setDocuments(await knowledgeApi.documents(courseId));
    });
  }

  return <section className="assistant-content">
    <div className="assistant-top">
      <button type="button" className="assistant-new" disabled={busy} onClick={reset}><LuPlus aria-hidden="true"/> New conversation</button>
      <button type="button" disabled={busy} aria-expanded={showHistory} onClick={() => setShowHistory(value => !value)}><LuHistory aria-hidden="true"/> Chat history</button>
    </div>
    {showHistory && <section className="assistant-history" aria-label="Chat history">
      {history.length === 0 && <p>No conversations yet.</p>}
      {history.map(chat => <div className="assistant-history-row" key={chat.id}>
        <button type="button" aria-current={session === chat.id ? "true" : undefined} disabled={busy} onClick={() => void openConversation(chat.id)}>{chat.title}</button>
        <button type="button" aria-label={`Delete conversation: ${chat.title}`} disabled={busy} onClick={() => void deleteConversation(chat.id)}><LuTrash2 aria-hidden="true"/></button>
      </div>)}
    </section>}
    {error && <p role="alert" className="border border-red-500 rounded p-3">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    <div ref={conversationRef} aria-label="Conversation" className="assistant-conversation" aria-live="polite">
      {messages.length === 0 && <div className="assistant-welcome"><h2>How can I help?</h2><p>Ask about your courses, request an explanation or study guide, or check upcoming assessments. I’ll search the material you can access.</p></div>}
      {messages.map(({ question, response }, index) => <article key={index} className="space-y-2">
        <p className="assistant-question">{question}</p>
        <div className="assistant-answer"><FormattedAnswer text={response.answer}/></div>
        <small>{response.kind === "schedule" ? "LMS assessment information" : response.kind === "restricted" ? "Assessment protection" : response.grounded ? "Supported by indexed sources" : "Limited evidence"} · {response.mode === "ollama" ? "Local AI" : "Offline extractive mode"}</small>
        {groupedSources(response.sources).map((citations, position) => <button key={citations[0].chunk_id} type="button" disabled={busy}
          className="assistant-citation" onClick={() => void openSource(citations)}>
          [{position + 1}] {citations[0].document}, page {citations[0].page}
        </button>)}
      </article>)}
      {busy && <p role="status">Processing locally…</p>}
    </div>
    {source && <aside className="assistant-source">
      <h2 className="font-semibold">{source.caption}</h2><FormattedAnswer text={source.text}/>
      {source.lessonPath && <a className="underline block" href={source.lessonPath}>Open published LMS lesson</a>}
      <button type="button" className="underline" onClick={() => setSource(null)}>Close source</button>
    </aside>}
    <form onSubmit={ask} className="assistant-composer">
      <label className="sr-only" htmlFor="assistant-question">Question</label>
      <input id="assistant-question" value={question} onChange={event => setQuestion(event.target.value)}
        maxLength={1500} placeholder="Ask a question…" className="flex-1 border rounded p-3" disabled={busy} />
      <button type="submit" className="rounded bg-sky-600 text-white px-4 disabled:opacity-50" disabled={busy || !question.trim()}>Ask</button>
    </form>
    {manager && <details>
      <summary>Assistant settings</summary>
      <label className="assistant-course">Manage course
        <select value={courseId ?? ""} disabled={busy} onChange={event => { setCourseId(event.target.value ? Number(event.target.value) : null); setFile(null); setApproved(false); setNotice(""); }}>
          <option value="">General LMS documents</option>
          {courses.map(course => <option key={course.id} value={course.id}>{course.title}</option>)}
        </select>
      </label>
      <details>
      <summary>Indexed documents ({documents.length})</summary>
      {documents.length === 0 && <p>No approved documents are indexed for this scope.</p>}
      {documents.map(document => <div key={document.id} className="assistant-document">
        <span className="flex-1">{document.name} · v{document.version} · {document.chunk_count} chunks</span>
        {canManage && !document.lesson_id && (user?.role === "ADMIN" || document.course_id !== null) && <>
          <button type="button" disabled={busy} className="underline" onClick={() => void changeDocument(document, "reindex")}>Reindex</button>
          <button type="button" disabled={busy} className="underline" onClick={() => void changeDocument(document, "remove")}>Remove</button>
        </>}
      </div>)}
      </details>
      {canManage && <>
      {courseId !== null && <section>
        <h3>Published lessons</h3>
        <p>Uncheck a lesson to exclude it, without changing what students can view.</p>
        {lessons.map(lesson => <label className="assistant-setting" key={lesson.id}>
          <input type="checkbox" checked={lesson.enabled} disabled={busy}
            onChange={event => void changeLesson(lesson, event.target.checked)}/>{lesson.title}
        </label>)}
      </section>}
      <form onSubmit={upload} className="assistant-upload">
        <h3 className="font-semibold">Add approved document</h3>
        <label className="block">Document <input aria-label="Document" type="file" accept=".pdf,.md,.txt,.html,.htm"
          key={courseId ?? "global"} disabled={busy} onChange={event => setFile(event.target.files?.[0] ?? null)} /></label>
        <label className="assistant-setting"><input type="checkbox" checked={approved} disabled={busy}
          onChange={event => setApproved(event.target.checked)} /> Approved training material, containing no private learner data or assessment questions/answers.</label>
        <button type="submit" disabled={busy || !file || !approved} className="bg-sky-600 text-white rounded px-3 py-2 disabled:opacity-50">Index document</button>
      </form>
      </>}
    </details>}
  </section>;
}
