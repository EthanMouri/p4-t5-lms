import { beforeEach, describe, expect, it, vi } from "vitest";
import { errorMessage, knowledgeApi, type Citation } from "./knowledgeApi";
import api from "../../api/axios";
vi.mock("../../api/axios", () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() } }));
const get = vi.mocked(api.get);
const post = vi.mocked(api.post);
const remove = vi.mocked(api.delete);

describe("Project 4 API client", () => {
  beforeEach(() => { vi.clearAllMocks(); });
  it("uses the P3 API client and exact gateway routes", async () => {
    get.mockResolvedValue({ data: [{ id: 7, title: "Java" }] });
    expect(await knowledgeApi.courses()).toEqual([{ id: 7, title: "Java" }]);
    expect(get).toHaveBeenCalledWith("/v1/knowledge/courses");
    post.mockResolvedValue({ data: { answer: "Java" } });
    expect(await knowledgeApi.ask("Java?", 7, "session")).toEqual({ answer: "Java" });
    expect(post).toHaveBeenCalledWith("/v1/ask", { question: "Java?", course_id: 7, session_id: "session" }, { timeout: 300000 });
    await knowledgeApi.askContextual("Explain this", "s", 7, "lesson");
    expect(post).toHaveBeenCalledWith("/v1/ask",{question:"Explain this",session_id:"s",automatic:true,context_course_id:7,context_lesson_id:"lesson"},{timeout:300000});
    await knowledgeApi.conversations();
    expect(get).toHaveBeenCalledWith("/v1/knowledge/conversations");
    await knowledgeApi.conversation("a/b");
    expect(get).toHaveBeenCalledWith("/v1/knowledge/conversations/a%2Fb");
    await knowledgeApi.deleteConversation("a/b");
    expect(remove).toHaveBeenCalledWith("/v1/knowledge/conversations/a%2Fb");
    await knowledgeApi.lessons(7);
    expect(get).toHaveBeenCalledWith("/v1/knowledge/courses/7/lessons");
    await knowledgeApi.preference(7,"a/b");
    expect(get).toHaveBeenCalledWith("/v1/knowledge/courses/7/lessons/a%2Fb/indexing");
    vi.mocked(api.put).mockResolvedValue({data:{enabled:false}});
    expect(await knowledgeApi.setPreference(7,"a/b",false)).toEqual({enabled:false});
    expect(api.put).toHaveBeenCalledWith("/v1/knowledge/courses/7/lessons/a%2Fb/indexing",{enabled:false});
    await knowledgeApi.syncLesson(7,"a/b");
    expect(post).toHaveBeenCalledWith("/v1/knowledge/courses/7/lessons/a%2Fb/sync",undefined,{timeout:300000});
    await knowledgeApi.importLesson(7,"lesson-id");
    expect(post).toHaveBeenCalledWith("/v1/knowledge/import-lesson",{course_id:7,lesson_id:"lesson-id",approved:true},{timeout:300000});
    await knowledgeApi.documents(null);
    expect(get).toHaveBeenCalledWith("/v1/documents", { params: { course_id: null } });
    const citation: Citation = { document: "a", document_id: "a/b", version: 1, page: 1, chunk_id: "c/d", course_id: 7 };
    get.mockResolvedValue({ data: { text: "Evidence" } });
    expect(await knowledgeApi.source(citation)).toBe("Evidence");
    expect(get).toHaveBeenCalledWith("/v1/documents/a%2Fb/source/c%2Fd");
    await knowledgeApi.reindex("a");
    expect(post).toHaveBeenCalledWith("/v1/reindex", { document_ids: ["a"] }, { timeout: 300000 });
    await knowledgeApi.remove("a/b");
    expect(remove).toHaveBeenCalledWith("/v1/documents/a%2Fb");
  });
  it("uploads documents using multipart and optional course scope", async () => {
    post.mockResolvedValue({ data: {} });
    const file = new File(["java"], "java.txt");
    await knowledgeApi.upload(file, null);
    const first = post.mock.calls[0][1] as FormData;
    expect(first.get("file")).toBe(file);
    expect(first.get("approved")).toBe("true");
    expect(first.get("course_id")).toBeNull();
    await knowledgeApi.upload(file, 7);
    expect((post.mock.calls[1][1] as FormData).get("course_id")).toBe("7");
  });
  it.each([401,403,404,413,415,429,503,500])("shows a safe error for %d", status => {
    expect(errorMessage({ response: { status } })).not.toBe("");
  });
  it("handles transport errors", () => {
    expect(errorMessage(null)).toContain("Unable");
    expect(errorMessage({})).toContain("Unable");
  });
});
