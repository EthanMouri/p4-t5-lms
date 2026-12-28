import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../../hooks/useAuth";
import { errorMessage, knowledgeApi, type Answer, type Citation, type CourseChoice, type DocumentInfo, type LessonChoice } from "./knowledgeApi";

export default function KnowledgeAssistant() {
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
  const [lessonId, setLessonId] = useState("");
  const [lessonApproved, setLessonApproved] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [approved, setApproved] = useState(false);
  const [source, setSource] = useState<{ caption: string; text: string; lessonPath?: string } | null>(null);
  const canManage = user?.role === "ADMIN" || (user?.role === "TEACHER" && courseId !== null);

  useEffect(() => {
    let active = true;
    knowledgeApi.courses().then(items => { if (active) setCourses(items); })
      .catch(error => { if (active) setError(errorMessage(error)); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    let active = true;
    knowledgeApi.documents(courseId).then(items => { if (active) setDocuments(items); })
      .catch(error => { if (active) setError(errorMessage(error)); });
    return () => { active = false; };
  }, [courseId]);

  useEffect(() => {
    let active = true;
    setLessons([]); setLessonId(""); setLessonApproved(false);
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

  async function importLesson(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!lessonId || courseId === null || !lessonApproved || busy) return;
    await run(async () => {
      const result = await knowledgeApi.importLesson(courseId, lessonId);
      setNotice(result.duplicate ? "Lesson already indexed." : "Published lesson indexed.");
      setLessonId(""); setLessonApproved(false);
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

  return <section className="space-y-4 p-4 max-w-5xl mx-auto">
    <header>
      <h1 className="text-2xl font-semibold">Knowledge Assistant</h1>
      <p>Ask questions about approved course material and learning policies. Answers cite indexed sources.</p>
    </header>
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
    <div aria-label="Conversation" className="min-h-40 border rounded-lg p-4 space-y-4" aria-live="polite">
      {messages.length === 0 && <p>Ask a question to get started.</p>}
      {messages.map(({ question, response }, index) => <article key={index} className="space-y-2">
        <p className="font-semibold">{question}</p>
        <div className="border-l-4 border-sky-500 pl-3 whitespace-pre-wrap">{response.answer}</div>
        <small>{response.grounded ? "Supported by indexed sources" : "Insufficient evidence"} · {response.mode === "ollama" ? "Local AI" : "Offline extractive mode"}</small>
        {response.sources.map((citation, position) => <button key={citation.chunk_id} type="button" disabled={busy}
          className="block underline text-sky-600" onClick={() => void openSource(citation)}>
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
    <form onSubmit={ask} className="flex gap-2">
      <label className="sr-only" htmlFor="assistant-question">Question</label>
      <input id="assistant-question" value={question} onChange={event => setQuestion(event.target.value)}
        maxLength={1500} placeholder="Ask about your course…" className="flex-1 border rounded p-3" disabled={busy} />
      <button type="submit" className="rounded bg-sky-600 text-white px-4 disabled:opacity-50" disabled={busy || !question.trim()}>Ask</button>
    </form>
    <section className="border rounded p-4 space-y-3">
      <h2 className="font-semibold">Indexed documents</h2>
      {documents.length === 0 && <p>No approved documents are indexed for this scope.</p>}
      {documents.map(document => <div key={document.id} className="flex flex-wrap gap-3 items-center border-b py-2">
        <span className="flex-1">{document.name} · v{document.version} · {document.chunk_count} chunks</span>
        {canManage && (user?.role === "ADMIN" || document.course_id !== null) && <>
          <button type="button" disabled={busy} className="underline" onClick={() => void changeDocument(document, "reindex")}>Reindex</button>
          <button type="button" disabled={busy} className="underline" onClick={() => void changeDocument(document, "remove")}>Remove</button>
        </>}
      </div>)}
      {canManage && courseId !== null && <form onSubmit={importLesson} className="space-y-3">
        <h3 className="font-semibold">Import published LMS lesson</h3>
        <label className="block">Lesson <select value={lessonId} disabled={busy} onChange={event => setLessonId(event.target.value)} className="border rounded p-2">
          <option value="">Choose a published lesson</option>
          {lessons.map(lesson => <option key={lesson.id} value={lesson.id}>{lesson.title}</option>)}
        </select></label>
        <label className="flex gap-2 items-center"><input type="checkbox" checked={lessonApproved} disabled={busy}
          onChange={event => setLessonApproved(event.target.checked)}/> Approve this published lesson for the assistant.</label>
        <button type="submit" disabled={busy || !lessonId || !lessonApproved} className="bg-sky-600 text-white rounded px-3 py-2 disabled:opacity-50">Index lesson</button>
      </form>}
      {canManage && <form onSubmit={upload} className="space-y-3">
        <h3 className="font-semibold">Add approved document</h3>
        <label className="block">Document <input aria-label="Document" type="file" accept=".pdf,.md,.txt,.html,.htm"
          key={courseId ?? "global"} disabled={busy} onChange={event => setFile(event.target.files?.[0] ?? null)} /></label>
        <label className="flex gap-2 items-center"><input type="checkbox" checked={approved} disabled={busy}
          onChange={event => setApproved(event.target.checked)} /> Approved training material, containing no private learner data.</label>
        <button type="submit" disabled={busy || !file || !approved} className="bg-sky-600 text-white rounded px-3 py-2 disabled:opacity-50">Index document</button>
      </form>}
    </section>
  </section>;
}
