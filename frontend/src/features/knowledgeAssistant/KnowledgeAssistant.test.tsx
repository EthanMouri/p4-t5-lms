import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import KnowledgeAssistant from "./KnowledgeAssistant";
import { knowledgeApi, type Answer, type DocumentInfo } from "./knowledgeApi";
import { useAuth } from "../../hooks/useAuth";
import type { User } from "../../interfaces/User";
vi.mock("../../hooks/useAuth", () => ({ useAuth: vi.fn() }));
vi.mock("./knowledgeApi", async importOriginal => ({
  ...await importOriginal<typeof import("./knowledgeApi")>(),
  knowledgeApi: { courses: vi.fn(), lessons: vi.fn(), importLesson: vi.fn(), preference: vi.fn(), setPreference: vi.fn(), syncLesson: vi.fn(), ask: vi.fn(), documents: vi.fn(), upload: vi.fn(), source: vi.fn(), reindex: vi.fn(), remove: vi.fn() }
}));
const api = vi.mocked(knowledgeApi);
const course = { id: 7, title: "Java" };
const doc: DocumentInfo = { id: "doc", name: "java.txt", version: 1, course_id: 7, chunk_count: 1, state: "INDEXED", model: "hash" };
const globalDoc = { ...doc, id: "global", name: "policy.txt", course_id: null };
const answer: Answer = { answer: "Java requires practice [1]", session_id:"s", grounded: true, mode:"ollama",
  sources:[{ document: "java.txt", document_id:"doc", chunk_id:"c", page:1, version:1, course_id:7 }] };
function auth(role: User["role"] | null) {
  vi.mocked(useAuth).mockReturnValue({ user: role ? { userId:1, firstName:"A", lastName:"B", email:"a@example.invalid", role } : null, setUser:vi.fn(), loading:false } as ReturnType<typeof useAuth>);
}
function openDetails(name: RegExp | string) {
  const summary = screen.getByText(name, { selector: "summary" });
  (summary.parentElement as HTMLDetailsElement).open = true;
}
function submitQuestion(value: string) {
  fireEvent.change(screen.getByLabelText("Question"), { target:{ value } });
  fireEvent.click(screen.getByRole("button", {name:"Ask"}));
}

describe("Knowledge Assistant", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    auth("STUDENT");
    api.courses.mockResolvedValue([course]);
    api.lessons.mockResolvedValue([{id:"lesson-id",title:"Lesson One",enabled:true}]);
    api.setPreference.mockResolvedValue({enabled:true});
    api.syncLesson.mockResolvedValue(doc);
    api.importLesson.mockResolvedValue(doc);
    api.documents.mockResolvedValue([]);
    api.ask.mockResolvedValue(answer);
    api.source.mockResolvedValue("Approved source text");
    api.upload.mockResolvedValue(doc);
    api.reindex.mockResolvedValue(undefined);
    api.remove.mockResolvedValue(undefined);
  });
  it("asks questions with scoped history and opens authorized citations", async () => {
    render(<KnowledgeAssistant/>);
    await screen.findByRole("option",{name:"Java"});
    expect(screen.queryByText("Add approved document")).toBeNull();
    expect(screen.getByRole("button",{name:"Ask"})).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:"7"}});
    submitQuestion("  Java? ");
    await screen.findByText("Java requires practice [1]");
    expect(api.ask).toHaveBeenCalledWith("Java?",7,null);
    expect(screen.getByText(/Local AI/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:/java.txt, page 1/}));
    await screen.findByText("Approved source text");
    expect(screen.queryByText("Open published LMS lesson")).toBeNull();
    fireEvent.click(screen.getByRole("button",{name:"Close source"}));
    expect(screen.queryByText("Approved source text")).toBeNull();
    api.ask.mockResolvedValue({ ...answer, answer:"Not enough evidence", grounded:false, mode:"extractive", sources:[] });
    submitQuestion("Unknown?");
    await screen.findByText("Not enough evidence");
    expect(api.ask).toHaveBeenLastCalledWith("Unknown?",7,"s");
    expect(screen.getByText(/Offline extractive mode/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"New conversation"}));
    expect(screen.queryByText("Not enough evidence")).toBeNull();
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:""}});
    submitQuestion("Policy?");
    await waitFor(() => expect(api.ask).toHaveBeenLastCalledWith("Policy?",null,null));
  });
  it("manages approved documents as a course teacher but not global material", async () => {
    auth("TEACHER");
    api.documents.mockResolvedValue([doc, globalDoc, {...doc,id:"lesson-doc",name:"lesson.txt",lesson_id:"lesson-id"}]);
    render(<KnowledgeAssistant/>);
    await screen.findByRole("option",{name:"Java"});
    expect(screen.queryByText("Add approved document")).toBeNull();
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:"7"}});
    await screen.findByText("Add approved document");
    openDetails("Assistant settings"); openDetails(/Indexed documents/);
    expect(screen.getAllByRole("button",{name:"Remove"})).toHaveLength(1);
    const lesson = await screen.findByLabelText("Lesson One");
    expect(lesson).toBeChecked();
    fireEvent.click(lesson);
    await screen.findByText("Lesson excluded from the assistant.");
    expect(api.setPreference).toHaveBeenCalledWith(7,"lesson-id",false);
    expect(lesson).not.toBeChecked();
    api.ask.mockResolvedValue({...answer,sources:[{...answer.sources[0],lesson_id:"lesson-id"}]});
    submitQuestion("Java?");
    await screen.findByText("Java requires practice [1]");
    fireEvent.click(screen.getByRole("button",{name:/java.txt, page 1/}));
    expect(await screen.findByText("Open published LMS lesson")).toHaveAttribute("href","/dashboard/courses/7/lessons/lesson-id");
    fireEvent.click(lesson);
    await screen.findByText("Lesson enabled for the assistant.");
    expect(api.syncLesson).toHaveBeenCalledWith(7,"lesson-id");
    const file = new File(["Java"],"java.txt");
    fireEvent.change(screen.getByLabelText("Document"),{target:{files:[file]}});
    expect(screen.getByRole("button",{name:"Index document"})).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/Approved training material/));
    fireEvent.click(screen.getByRole("button",{name:"Index document"}));
    await screen.findByText("Document indexed.");
    expect(api.upload).toHaveBeenCalledWith(file,7);
    fireEvent.click(screen.getByRole("button",{name:"Reindex"}));
    await screen.findByText("Document reindexed.");
    expect(api.reindex).toHaveBeenCalledWith("doc");
    fireEvent.click(screen.getByRole("button",{name:"Remove"}));
    await screen.findByText("Document removed.");
    expect(api.remove).toHaveBeenCalledWith("doc");
  });
  it("shows progress and failed preference updates and permits retry", async () => {
    auth("TEACHER");
    let rejectPreference!: (reason: unknown) => void;
    api.setPreference.mockReturnValueOnce(new Promise((_, reject) => { rejectPreference = reject; }));
    render(<KnowledgeAssistant initialCourseId={7}/>);
    await screen.findByRole("option", { name: "Java" });
    openDetails("Assistant settings");
    const lesson = await screen.findByLabelText("Lesson One");
    expect(lesson).toBeChecked();
    fireEvent.click(lesson);
    expect(lesson).toBeDisabled();
    expect(screen.getByText("Processing locally…")).toBeInTheDocument();
    await act(async () => rejectPreference({ response: { status: 503 } }));
    expect(screen.getByRole("alert")).toHaveTextContent("unavailable");
    expect(lesson).toBeEnabled();
    expect(lesson).toBeChecked();
    fireEvent.click(lesson);
    await screen.findByText("Lesson excluded from the assistant.");
    expect(lesson).not.toBeChecked();
  });
  it("lets admins upload global documents and reports duplicates and request errors", async () => {
    auth("ADMIN");
    api.documents.mockResolvedValue([globalDoc]);
    api.upload.mockResolvedValue({...globalDoc,duplicate:true});
    render(<KnowledgeAssistant/>);
    await screen.findByText(/policy.txt/);
    openDetails("Assistant settings");
    fireEvent.change(screen.getByLabelText("Document"),{target:{files:[]}});
    fireEvent.change(screen.getByLabelText("Document"),{target:{files:[new File(["policy"],"policy.txt")]}});
    fireEvent.click(screen.getByLabelText(/Approved training material/));
    fireEvent.click(screen.getByRole("button",{name:"Index document"}));
    await screen.findByText("This document is already indexed.");
    api.ask.mockRejectedValue({response:{status:503}});
    submitQuestion("Policy?");
    await screen.findByRole("alert");
    expect(screen.getByRole("alert")).toHaveTextContent("unavailable");
  });
  it("handles failed initial fetches and unmounts", async () => {
    auth(null);
    api.courses.mockRejectedValue(new Error("bad"));
    api.documents.mockRejectedValue(new Error("bad"));
    const {unmount} = render(<KnowledgeAssistant/>);
    await screen.findByRole("alert");
    unmount();
    let resolveCourses!: (items: typeof course[]) => void;
    let rejectDocuments!: (err: Error) => void;
    api.courses.mockReturnValue(new Promise(resolve => {resolveCourses=resolve;}));
    api.documents.mockReturnValue(new Promise((_,reject)=>{rejectDocuments=reject;}));
    const second=render(<KnowledgeAssistant/>);
    second.unmount();
    await act(async()=>{resolveCourses([course]); rejectDocuments(new Error("late"));});
  });
  it("ignores late success and failure after a course effect is canceled", async () => {
    let rejectCourses!: (err: Error) => void;
    let resolveDocuments!: (data: DocumentInfo[]) => void;
    api.courses.mockReturnValue(new Promise((_,reject)=>{rejectCourses=reject;}));
    api.documents.mockReturnValue(new Promise(resolve=>{resolveDocuments=resolve;}));
    const {unmount}=render(<KnowledgeAssistant/>);
    unmount();
    await act(async()=>{rejectCourses(new Error("late")); resolveDocuments([doc]);});
  });
  it("handles unavailable and canceled lesson lists, and requires approval", async () => {
    auth("ADMIN");
    api.lessons.mockRejectedValueOnce({response:{status:503}});
    render(<KnowledgeAssistant/>);
    await screen.findByRole("option",{name:"Java"});
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:"7"}});
    await screen.findByRole("alert");
    expect(api.setPreference).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:""}});
    let resolve!: (data:{id:string;title:string;enabled:boolean}[])=>void;
    api.lessons.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:"7"}});
    fireEvent.change(screen.getByLabelText("Course"),{target:{value:""}});
    await act(async()=>resolve([{id:"late",title:"Late",enabled:true}]));
    expect(screen.queryByText("Late")).toBeNull();
  });
  it("does not send empty forms", async () => {
    auth("ADMIN");
    const {container}=render(<KnowledgeAssistant/>);
    await screen.findByRole("option",{name:"Java"});
    const forms=container.querySelectorAll("form");
    fireEvent.submit(forms[0]);
    fireEvent.submit(forms[1]);
    expect(api.ask).not.toHaveBeenCalled();
    expect(api.upload).not.toHaveBeenCalled();
  });
});
