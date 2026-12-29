/** @file Loads an authorized database draft and connects the existing rich lesson form. */
import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useLocation, useParams } from "react-router";
import type { Lesson } from "../../interfaces/Lessons/Lesson";
import { courseModulesPath, lessonEditorPath } from "../../features/learningContent/learningContent";
import { useAuth } from "../../hooks/useAuth";
import { useLessonEditor } from "../../hooks/useLessonEditor";
import { createDatabaseLesson, saveDatabaseLesson } from "../../api/lessonEditorApi";
import { getLearningContentErrorMessage } from "../../utils/getLearningContentErrorMessage";
import { knowledgeApi } from "../../features/knowledgeAssistant/knowledgeApi";
import LessonEditorForm from "../../components/Lessons/Editor/LessonEditorForm";

/** Shows a form only after the backend confirms teacher ownership or admin access. */
export default function LessonEditorPage() {
  const { courseId: rawId, moduleId, lessonId } = useParams();
  const courseId = Number(rawId);
  const { user, loading: authLoading } = useAuth();
  const { data: editor, module, error: editorError, loading: editorLoading } = useLessonEditor(courseId, lessonId, moduleId);
  const location = useLocation();
  const blankLesson = useMemo<Lesson>(() => ({ id: crypto.randomUUID(), moduleId: moduleId ?? "", name: "",
    learningObjectives: [""], description: { type: "doc", content: [{ type: "paragraph" }] } }), [moduleId]);
  const [preference, setPreference] = useState<boolean | null>(null);
  // Keep a partially saved new draft only for this editor route and account.
  const createdDraft = useMemo<{ current: { id: string; version: number } | null }>(
    () => ({ current: null }), [location.pathname, user?.userId]);
  useEffect(() => {
    let active = true;
    setPreference(null);
    if (user && editor && lessonId && editor.moduleId === moduleId) {
      knowledgeApi.preference(courseId, lessonId)
        .then(value => { if (active) setPreference(value.enabled); })
        .catch(() => { if (active) setPreference(null); });
    }
    return () => { active = false; };
  }, [courseId, lessonId, editor, moduleId, user]);
  if (authLoading) return <p role="status">Checking your account…</p>;
  if (!user) return <Navigate to="/login" replace />;
  const backTo = `${courseModulesPath(courseId)}?view=edit`;
  const failure = editorError ?? (!moduleId || !Number.isInteger(courseId) || courseId < 1 ? "Choose a valid course and module." : undefined);
  if (failure) return <main className="learning-page"><div className="learning-container">
    <p className="learning-error" role="alert">{failure}</p><Link className="learning-back" to={backTo}>Back to course modules</Link>
  </div></main>;
  if (editorLoading || !module || lessonId && !editor) return <p role="status">Loading lesson editor…</p>;
  if (editor && editor.moduleId !== moduleId)
    return <Navigate to={lessonEditorPath(courseId, editor.moduleId, editor.id)} replace />;
  const initialLesson: Lesson = editor ? { ...editor.draft, id: editor.id, moduleId: editor.moduleId } : blankLesson;
  return <LessonEditorForm key={`${location.pathname}:${user.userId}:${editor?.version ?? "new"}`}
    initialLesson={initialLesson} courseId={courseId} isNew={!lessonId} moduleName={module.moduleName}
    initialIndexing={lessonId ? preference : true}
    onSave={async (lesson, publish, indexing) => {
      try {
        // The opt-out must exist before publishing, including a brand-new lesson.
        // Create a draft first only when an ID is needed to persist an opt-out.
        let record = editor ?? createdDraft.current;
        if (!record && publish && !indexing) {
          record = await createDatabaseLesson(courseId, module.moduleId, lesson, false);
          createdDraft.current = record;
        }
        if (record && publish) await knowledgeApi.setPreference(courseId, record.id, indexing);
        const saved = record
          ? await saveDatabaseLesson(courseId, { ...lesson, id: record.id }, record.version, publish)
          : await createDatabaseLesson(courseId, module.moduleId, lesson, publish);
        createdDraft.current = saved;
        // Publication should not wait for local embedding. Asking a question also
        // refreshes published content, so an interrupted background sync is retried.
        if (publish && indexing) void knowledgeApi.syncLesson(courseId, saved.id).catch(() => undefined);
      } catch (error) { throw new Error(getLearningContentErrorMessage(error, "save"), { cause: error }); }
    }} />;
}
