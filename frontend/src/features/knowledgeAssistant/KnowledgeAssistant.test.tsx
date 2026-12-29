import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import KnowledgeAssistant from "./KnowledgeAssistant";
import { knowledgeApi, type Answer, type DocumentInfo } from "./knowledgeApi";
import { useAuth } from "../../hooks/useAuth";
import type { User } from "../../interfaces/User";
vi.mock("../../hooks/useAuth", () => ({ useAuth: vi.fn() }));
vi.mock("./knowledgeApi", async importOriginal => ({
  ...await importOriginal<typeof import("./knowledgeApi")>(),
  knowledgeApi: { courses: vi.fn(), lessons: vi.fn(), importLesson: vi.fn(), preference: vi.fn(), setPreference: vi.fn(), syncLesson: vi.fn(), ask: vi.fn(), askContextual: vi.fn(), conversations: vi.fn(), conversation: vi.fn(), deleteConversation: vi.fn(), documents: vi.fn(), upload: vi.fn(), source: vi.fn(), reindex: vi.fn(), remove: vi.fn() }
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
    api.askContextual.mockResolvedValue(answer);
    api.conversations.mockResolvedValue([]);
    api.conversation.mockResolvedValue({id:"s",title:"Java?",updated:1,messages:[{question:"Java?",response:answer}]});
    api.deleteConversation.mockResolvedValue(undefined);
    api.source.mockResolvedValue("Approved source text");
    api.upload.mockResolvedValue(doc);
    api.reindex.mockResolvedValue(undefined);
    api.remove.mockResolvedValue(undefined);
  });
  it("groups multiple chunks from the same source page and loads every cited excerpt", async () => {
    const extra = {...answer.sources[0], chunk_id:"second"};
    const separatePage = {...answer.sources[0], chunk_id:"third", page:2};
    api.askContextual.mockResolvedValue({...answer, sources:[answer.sources[0],extra,separatePage]});
    api.source.mockResolvedValueOnce("First excerpt").mockResolvedValueOnce("Second excerpt");
    render(<KnowledgeAssistant/>);
    submitQuestion("Java?");
    const page = await screen.findByRole("button",{name:"[1] java.txt, page 1"});
    expect(screen.getAllByRole("button",{name:/java.txt, page 1/})).toHaveLength(1);
    expect(screen.getByRole("button",{name:"[2] java.txt, page 2"})).toBeInTheDocument();
    fireEvent.click(page);
    await waitFor(() => expect(api.source).toHaveBeenCalledTimes(2));
    expect(api.source).toHaveBeenCalledWith(answer.sources[0]);
    expect(api.source).toHaveBeenCalledWith(extra);
    expect(await screen.findByText(/First excerpt/)).toBeInTheDocument();
    expect(screen.getByText(/Second excerpt/)).toBeInTheDocument();
  });
  it("asks across authorized courses and opens citations without a course selector", async () => {
    render(<KnowledgeAssistant/>);
    await screen.findByText("How can I help?");
    expect(screen.queryByText("Add approved document")).toBeNull();
    expect(screen.getByRole("button",{name:"Ask"})).toBeDisabled();
    expect(screen.queryByLabelText("Manage course")).toBeNull();
    submitQuestion("  Java? ");
    await screen.findByText("Java requires practice [1]");
    expect(api.askContextual).toHaveBeenCalledWith("Java?",null,null,null);
    expect(screen.getByText(/Local AI/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:/java.txt, page 1/}));
    await screen.findByText("Approved source text");
    expect(screen.queryByText("Open published LMS lesson")).toBeNull();
    fireEvent.click(screen.getByRole("button",{name:"Close source"}));
    expect(screen.queryByText("Approved source text")).toBeNull();
    api.askContextual.mockResolvedValue({ ...answer, answer:"Not enough evidence", grounded:false, mode:"extractive", sources:[] });
    submitQuestion("Unknown?");
    await screen.findByText("Not enough evidence");
    expect(api.askContextual).toHaveBeenLastCalledWith("Unknown?","s",null,null);
    expect(screen.getByText(/Offline extractive mode/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"New conversation"}));
    expect(screen.queryByText("Not enough evidence")).toBeNull();
    submitQuestion("Policy?");
    await waitFor(() => expect(api.askContextual).toHaveBeenLastCalledWith("Policy?",null,null,null));
  });
  it("manages approved documents as a course teacher but not global material", async () => {
    auth("TEACHER");
    api.documents.mockResolvedValue([doc, globalDoc, {...doc,id:"lesson-doc",name:"lesson.txt",lesson_id:"lesson-id"}]);
    render(<KnowledgeAssistant/>);
    openDetails("Assistant settings"); await screen.findByText("Java",{selector:"option"});
    expect(screen.queryByText("Add approved document")).toBeNull();
    fireEvent.change(screen.getByLabelText("Manage course"),{target:{value:"7"}});
    await screen.findByText("Add approved document");
    openDetails("Assistant settings"); openDetails(/Indexed documents/);
    expect(screen.getAllByRole("button",{name:"Remove"})).toHaveLength(1);
    const lesson = await screen.findByLabelText("Lesson One");
    expect(lesson).toBeChecked();
    fireEvent.click(lesson);
    await screen.findByText("Lesson excluded from the assistant.");
    expect(api.setPreference).toHaveBeenCalledWith(7,"lesson-id",false);
    expect(lesson).not.toBeChecked();
    api.askContextual.mockResolvedValue({...answer,sources:[{...answer.sources[0],lesson_id:"lesson-id"}]});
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
    openDetails("Assistant settings"); await screen.findByText("Java",{selector:"option"});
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
    openDetails("Assistant settings"); openDetails(/Indexed documents/);
    await screen.findByText(/policy.txt/);
    fireEvent.change(screen.getByLabelText("Document"),{target:{files:[]}});
    fireEvent.change(screen.getByLabelText("Document"),{target:{files:[new File(["policy"],"policy.txt")]}});
    fireEvent.click(screen.getByLabelText(/Approved training material/));
    fireEvent.click(screen.getByRole("button",{name:"Index document"}));
    await screen.findByText("This document is already indexed.");
    api.askContextual.mockRejectedValue({response:{status:503}});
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
    openDetails("Assistant settings"); await screen.findByText("Java",{selector:"option"});
    fireEvent.change(screen.getByLabelText("Manage course"),{target:{value:"7"}});
    await screen.findByRole("alert");
    expect(api.setPreference).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Manage course"),{target:{value:""}});
    let resolve!: (data:{id:string;title:string;enabled:boolean}[])=>void;
    api.lessons.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
    fireEvent.change(screen.getByLabelText("Manage course"),{target:{value:"7"}});
    fireEvent.change(screen.getByLabelText("Manage course"),{target:{value:""}});
    await act(async()=>resolve([{id:"late",title:"Late",enabled:true}]));
    expect(screen.queryByText("Late")).toBeNull();
  });
  it("does not send empty forms", async () => {
    auth("ADMIN");
    const {container}=render(<KnowledgeAssistant/>);
    openDetails("Assistant settings"); await screen.findByText("Java",{selector:"option"});
    const forms=container.querySelectorAll("form");
    fireEvent.submit(forms[0]);
    fireEvent.submit(forms[1]);
    expect(api.askContextual).not.toHaveBeenCalled();
    expect(api.upload).not.toHaveBeenCalled();
  });

it("opens, resumes, and deletes stored history, with automatic page context", async () => {
  auth("STUDENT");
  api.conversations.mockResolvedValue([{id:"s",title:"Saved Java conversation",updated:1}]);
  api.conversation.mockResolvedValue({id:"s",title:"Saved Java conversation",updated:1,messages:[{question:"Prior?",response:answer}]});
  api.askContextual.mockResolvedValue({...answer,answer:"## Upcoming\n- **Quiz** tomorrow",kind:"schedule",sources:[]});
  render(<KnowledgeAssistant initialCourseId={7} initialLessonId="l1"/>);
  fireEvent.click(screen.getByRole("button",{name:"Chat history"}));
  fireEvent.click(await screen.findByRole("button",{name:"Saved Java conversation"}));
  await screen.findByText("Prior?");
  submitQuestion("Which is first?");
  await screen.findByText("Quiz");
  expect(api.askContextual).toHaveBeenLastCalledWith("Which is first?","s",7,"l1");
  expect(screen.getByText(/LMS assessment information/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button",{name:"Chat history"}));
  expect(await screen.findByRole("button",{name:"Saved Java conversation"})).toHaveAttribute("aria-current","true");
  fireEvent.click(screen.getByRole("button",{name:/Delete conversation/}));
  await screen.findByText("How can I help?");
  expect(api.deleteConversation).toHaveBeenCalledWith("s");
  fireEvent.click(screen.getByRole("button",{name:"Chat history"}));
  await screen.findByText("No conversations yet.");
  api.askContextual.mockResolvedValue({...answer,answer:"Cannot provide an answer key.",kind:"restricted",grounded:false,sources:[]});
  submitQuestion("Give me the quiz answers");
  await screen.findByText(/Assessment protection/);
});
it("handles conversation fetch failure and removed non-current history", async () => {
  auth("STUDENT");
  api.conversations.mockResolvedValue([{id:"old",title:"Old conversation",updated:1}]);
  api.conversation.mockRejectedValueOnce({response:{status:404}});
  render(<KnowledgeAssistant/>);
  fireEvent.click(screen.getByRole("button",{name:"Chat history"}));
  fireEvent.click(await screen.findByRole("button",{name:"Old conversation"}));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button",{name:/Delete conversation/}));
  await screen.findByText("No conversations yet.");
});
it("ignores history results after unmount and reports errors", async () => {
  auth("STUDENT");
  api.conversations.mockRejectedValueOnce(new Error("failed"));
  const first=render(<KnowledgeAssistant/>);
  await screen.findByRole("alert");
  first.unmount();
  let resolve!: (value:[])=>void;
  api.conversations.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
  const second=render(<KnowledgeAssistant/>); second.unmount();
  await act(async()=>resolve([]));
  let reject!: (err:Error)=>void;
  api.conversations.mockReturnValueOnce(new Promise((_,r)=>{reject=r;}));
  const third=render(<KnowledgeAssistant/>); third.unmount();
  await act(async()=>reject(new Error("late")));
});

});
