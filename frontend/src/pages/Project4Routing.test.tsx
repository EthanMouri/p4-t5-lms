import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import App from "../App";
import { AuthContext } from "../interfaces/AuthContextType";
import type { User } from "../interfaces/User";
vi.mock("../features/knowledgeAssistant/knowledgeApi",()=>({
  knowledgeApi:{courses:vi.fn().mockResolvedValue([]),documents:vi.fn().mockResolvedValue([])},
  errorMessage:()=> "Unavailable",
}));
const user:User={userId:1,email:"student@example.test",firstName:"A",lastName:"B",role:"STUDENT"};
it("registers the actual knowledge assistant inside the protected Project 3 dashboard",async()=>{
  render(<AuthContext.Provider value={{user,loading:false,setUser:vi.fn()}}>
    <MemoryRouter initialEntries={["/dashboard/knowledge"]}><App/></MemoryRouter>
  </AuthContext.Provider>);
  expect(await screen.findByRole("heading",{name:"Knowledge Assistant"})).toBeInTheDocument();
  expect(screen.getByRole("link",{name:"Knowledge Assistant"})).toHaveAttribute("href","/dashboard/knowledge");
  expect(screen.getByRole("button",{name:"Ask"})).toBeDisabled();
});
