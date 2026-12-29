import { useState } from "react";
import { useLocation } from "react-router";
import { LuBot, LuX } from "react-icons/lu";
import KnowledgeAssistant from "./KnowledgeAssistant";
import "./assistant.css";

/** Assessment routes never mount the assistant, including attempts and previews. */
export default function AssistantLauncher() {
  const { pathname } = useLocation();
  if (/(?:^|\/)assessments(?:\/|$)/i.test(pathname)) return null;
  const course = pathname.match(/^\/dashboard\/(?:courses|classes)\/(\d+)(?:\/|$)/);
  const lesson = pathname.match(/\/lessons\/([^/]+)(?:\/edit)?$/);
  return <Launcher initialCourseId={course ? Number(course[1]) : null} initialLessonId={lesson?.[1] ?? null}/>;
}

function Launcher({ initialCourseId, initialLessonId }: { initialCourseId: number | null; initialLessonId: string | null }) {
  const [open, setOpen] = useState(false);
  const [started, setStarted] = useState(false);
  return <div className="lms-assistant">
    {started && <aside hidden={!open} id="assistant-panel" className="assistant-panel" role="dialog" aria-label="Knowledge Assistant"
      onKeyDown={event => { if (event.key === "Escape") setOpen(false); }}>
      <div className="assistant-panel-header">
        <LuBot aria-hidden="true" size={26}/>
        <strong>Knowledge Assistant</strong>
        <button type="button" aria-label="Close chatbot" onClick={() => setOpen(false)}><LuX size={22}/></button>
      </div>
      <KnowledgeAssistant initialCourseId={initialCourseId} initialLessonId={initialLessonId}/>
    </aside>}
    <button type="button" className="assistant-launcher" aria-label={open ? "Close assistant" : "Open assistant"}
      aria-expanded={open} aria-controls={open ? "assistant-panel" : undefined} onClick={() => { setStarted(true); setOpen(value => !value); }}>
      {open ? <LuX size={28} aria-hidden="true"/> : <LuBot size={30} aria-hidden="true"/>}
    </button>
  </div>;
}
