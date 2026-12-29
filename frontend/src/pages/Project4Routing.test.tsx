import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, useNavigate } from "react-router";
import { expect, it, vi } from "vitest";
import App from "../App";
import AssistantLauncher from "../features/knowledgeAssistant/AssistantLauncher";
import { AuthContext } from "../interfaces/AuthContextType";
import type { User } from "../interfaces/User";
vi.mock("../features/knowledgeAssistant/knowledgeApi",()=>({
  knowledgeApi:{courses:vi.fn().mockResolvedValue([{id:7,title:"Java"}]),documents:vi.fn().mockResolvedValue([]),conversations:vi.fn().mockResolvedValue([])},
  errorMessage:()=> "Unavailable",
}));
const user:User={userId:1,email:"student@example.test",firstName:"A",lastName:"B",role:"STUDENT"};
function shell(content: React.ReactNode,path:string) {
  return render(<AuthContext.Provider value={{user,loading:false,setUser:vi.fn()}}>
    <MemoryRouter initialEntries={[path]}>{content}</MemoryRouter>
  </AuthContext.Provider>);
}
it("uses the corner button as the only assistant entrance and closes the sidebar",async()=>{
  shell(<App/>,"/dashboard/knowledge");
  expect(screen.queryByRole("link",{name:"Knowledge Assistant"})).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Open assistant"}));
  const panel=await screen.findByRole("dialog",{name:"Knowledge Assistant"});
  expect(screen.getByRole("button",{name:"Ask"})).toBeDisabled();
  await screen.findByText("How can I help?");
  fireEvent.keyDown(panel,{key:"Escape"});
  expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Open assistant"}));
  fireEvent.click(screen.getByRole("button",{name:"Close chatbot"}));
  expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Open assistant"}));
  fireEvent.click(screen.getByRole("button",{name:"Close assistant"}));
  expect(screen.queryByRole("dialog")).toBeNull();
});
it("automatically scopes to a course and unmounts the assistant during assessments",async()=>{
  function Navigation() {
    const navigate=useNavigate();
    return <><button onClick={()=>navigate("/dashboard/courses/7/modules/m/assessments/new")}>Assessment</button>
      <button onClick={()=>navigate("/dashboard/courses/7/lessons/l")}>Lesson</button><AssistantLauncher/></>;
  }
  shell(<Navigation/>,"/dashboard/courses/7/lessons/l");
  fireEvent.click(screen.getByRole("button",{name:"Open assistant"}));
  await waitFor(()=>expect(screen.queryByLabelText("Manage course")).toBeNull());
  fireEvent.keyDown(screen.getByRole("dialog"),{key:"Enter"});
  expect(screen.getByRole("dialog")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button",{name:"Assessment"}));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.queryByRole("button",{name:"Open assistant"})).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Lesson"}));
  expect(screen.getByRole("button",{name:"Open assistant"})).toBeInTheDocument();
  expect(screen.queryByRole("dialog")).toBeNull();
});
it.each(["/dashboard/assessments","/dashboard/assessments/4/attempts/9","/dashboard/assessments/4/preview","/dashboard/courses/7/modules/m/assessments/4/edit"])("hides assistant on %s",(path)=>{
  shell(<AssistantLauncher/>,path);
  expect(screen.queryByRole("button",{name:"Open assistant"})).toBeNull();
});
