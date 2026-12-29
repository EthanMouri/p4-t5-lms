import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../../hooks/useAuth";
import { errorMessage, knowledgeApi, type Answer, type Citation, type CourseChoice, type DocumentInfo, type LessonChoice } from "./knowledgeApi";

export default function KnowledgeAssistant({ initialCourseId = null }: { initialCourseId?: number | null }) {
  const { user } = useAuth();
  const [courseId, setCourseId] = useState<number | null>(null);
  const [courses, setCourses] = useState<CourseChoice[]>([]);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<{ question: string; response: Answer }[]>([]);
  const [session, setSession] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [lessons, setLessons] = useState<LessonChoice[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [approved, setApproved] = useState(false);
  const [source, setSource] = useState<{ caption: string; text: string; lessonPath?: string } | null>(null);
  const canManage = user?.role === "ADMIN" || (user?.role === "TEACHER" && courseId !== null);

  useEffect(() => {
    let active = true;
    knowledgeApi.courses().then(items => { if (active) { setCourses(items); if (items.some(item => item.id === initialCourseId)) setCourseId(initialCourseId); } })
      .catch(error => { if (active) setError(errorMessage(error)); });
    return () => { active = false; };
  }, [initialCourseId]);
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
    setMessages([]); setSession(null); setSource(null); setError(""); setNotice("");
  }

  async function run(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  }

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const current = question.trim();
    if (!current || busy) return;
    await run(async () => {
      const response = await knowledgeApi.ask(current, courseId, session);
      setMessages(previous => [...previous, { question: current, response }]);
      setSession(response.session_id); setQuestion("");
      setDocuments(await knowledgeApi.documents(courseId));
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

  async function openSource(citation: Citation) {
    await run(async () => setSource({ caption: `${citation.document} · Page ${citation.page}`, text: await knowledgeApi.source(citation), lessonPath: citation.lesson_id && citation.course_id !== null ? `/dashboard/courses/${citation.course_id}/lessons/${encodeURIComponent(citation.lesson_id)}` : undefined }));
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
    <p>Ask about published course material and learning policies.</p>
    <div className="flex flex-wrap gap-3 items-end">
      <label className="flex flex-col gap-1">Course
        <select value={courseId ?? ""} disabled={busy} className="border rounded p-2"
          onChange={event => { setCourseId(event.target.value ? Number(event.target.value) : null); setFile(null); setApproved(false); reset(); }}>
          <option value="">General LMS knowledge</option>
          {courses.map(course => <option key={course.id} value={course.id}>{course.title}</option>)}
        </select>
      </label>
      <button type="button" className="border rounded px-3 py-2" disabled={busy} onClick={reset}>New conversation</button>
    </div>
    {error && <p role="alert" className="border border-red-500 rounded p-3">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    <div aria-label="Conversation" className="assistant-conversation" aria-live="polite">
      {messages.length === 0 && <p>Ask a question to get started.</p>}
      {messages.map(({ question, response }, index) => <article key={index} className="space-y-2">
        <p className="assistant-question">{question}</p>
        <div className="assistant-answer">{response.answer}</div>
        <small>{response.grounded ? "Supported by indexed sources" : "Insufficient evidence"} · {response.mode === "ollama" ? "Local AI" : "Offline extractive mode"}</small>
        {response.sources.map((citation, position) => <button key={citation.chunk_id} type="button" disabled={busy}
          className="assistant-citation" onClick={() => void openSource(citation)}>
          [{position + 1}] {citation.document}, page {citation.page}
        </button>)}
      </article>)}
      {busy && <p role="status">Processing locally…</p>}
    </div>
    {source && <aside className="border rounded p-4 space-y-2">
      <h2 className="font-semibold">{source.caption}</h2><p className="whitespace-pre-wrap">{source.text}</p>
      {source.lessonPath && <a className="underline block" href={source.lessonPath}>Open published LMS lesson</a>}
      <button type="button" className="underline" onClick={() => setSource(null)}>Close source</button>
    </aside>}
    <form onSubmit={ask} className="assistant-composer">
      <label className="sr-only" htmlFor="assistant-question">Question</label>
      <input id="assistant-question" value={question} onChange={event => setQuestion(event.target.value)}
        maxLength={1500} placeholder="Ask about your course…" className="flex-1 border rounded p-3" disabled={busy} />
      <button type="submit" className="rounded bg-sky-600 text-white px-4 disabled:opacity-50" disabled={busy || !question.trim()}>Ask</button>
    </form>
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
    {canManage && <details>
      <summary>Assistant settings</summary>
      {courseId !== null && <section>
        <h3>Published lessons</h3>
        <p>Uncheck a lesson to exclude it, without changing what students can view.</p>
        {lessons.map(lesson => <label className="assistant-setting" key={lesson.id}>
          <input type="checkbox" checked={lesson.enabled} disabled={busy}
            onChange={event => void changeLesson(lesson, event.target.checked)}/>{lesson.title}
        </label>)}
      </section>}
      <form onSubmit={upload} className="space-y-3">
        <h3 className="font-semibold">Add approved document</h3>
        <label className="block">Document <input aria-label="Document" type="file" accept=".pdf,.md,.txt,.html,.htm"
          key={courseId ?? "global"} disabled={busy} onChange={event => setFile(event.target.files?.[0] ?? null)} /></label>
        <label className="flex gap-2 items-center"><input type="checkbox" checked={approved} disabled={busy}
          onChange={event => setApproved(event.target.checked)} /> Approved training material, containing no private learner data.</label>
        <button type="submit" disabled={busy || !file || !approved} className="bg-sky-600 text-white rounded px-3 py-2 disabled:opacity-50">Index document</button>
      </form>
    </details>}
  </section>;
}
