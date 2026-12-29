import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { render, renderHook, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router";
import type { AxiosResponse } from "axios";
import AuthProvider from "../AuthProvider";
import { AuthContext } from "../interfaces/AuthContextType";
import { useAuth } from "../hooks/useAuth";
import type { User } from "../interfaces/User";
import * as auth from "../api/authService";
import Login from "./Login";
import Register from "./Register";
import DashboardPage from "./DashboardPage";
import GuestRoute from "../components/Routes/GuestRoute";
import ProtectedRoute from "../components/Routes/ProtectedRoute";
vi.mock("../api/authService",()=>({getCurrentUser:vi.fn(),login:vi.fn(),logout:vi.fn(),register:vi.fn()}));
const a=vi.mocked(auth);
const user:User={userId:1,email:"a@example.test",firstName:"A",lastName:"B",role:"STUDENT"};
const response=(data:unknown)=>({data} as AxiosResponse);
beforeEach(()=>{vi.resetAllMocks();vi.spyOn(console,"error").mockImplementation(()=>{});});
afterEach(()=>{cleanup();vi.restoreAllMocks();});
it("auth provider checks real profile shape, failure, and missing context",async()=>{
  let resolve!:(r:AxiosResponse)=>void;
  a.getCurrentUser.mockReturnValueOnce(new Promise(r=>{resolve=r;}));
  const first=renderHook(()=>useAuth(),{wrapper:AuthProvider});
  expect(first.result.current.loading).toBe(true);
  resolve(response(user));
  await waitFor(()=>expect(first.result.current.user).toEqual(user));
  expect(first.result.current.loading).toBe(false);
  first.unmount();
  a.getCurrentUser.mockResolvedValueOnce(response({role:"ADMIN"}));
  const invalid=renderHook(()=>useAuth(),{wrapper:AuthProvider});
  await waitFor(()=>expect(invalid.result.current.loading).toBe(false));
  expect(invalid.result.current.user).toBeNull();
  invalid.unmount();
  a.getCurrentUser.mockRejectedValueOnce(new Error("unauthenticated"));
  const failure=renderHook(()=>useAuth(),{wrapper:AuthProvider});
  await waitFor(()=>expect(failure.result.current.loading).toBe(false));
  expect(failure.result.current.user).toBeNull();
  expect(()=>renderHook(()=>useAuth())).toThrow("AuthProvider");
});
function showRoute(path:string,actor:User|null,loading=false) {
  const setUser=vi.fn();
  const result=render(<AuthContext.Provider value={{user:actor,loading,setUser}}>
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<GuestRoute/>}><Route path="/login" element={<Login/>}/><Route path="/register" element={<Register/>}/></Route>
        <Route element={<ProtectedRoute/>}><Route path="/dashboard" element={<DashboardPage/>}>
          <Route index element={<p>Dashboard content</p>}/><Route path="knowledge" element={<p>Assistant content</p>}/>
        </Route></Route>
      </Routes>
    </MemoryRouter></AuthContext.Provider>);
  return {...result,setUser};
}
it("protects knowledge route and redirects guests without fetching assistant data",()=>{
  showRoute("/dashboard/knowledge",null,true);
  expect(screen.getByText("Loading...")).toBeInTheDocument();
  cleanup();
  showRoute("/dashboard/knowledge",null);
  expect(screen.getByRole("heading",{name:"Login"})).toBeInTheDocument();
  cleanup();
  showRoute("/login",user,true);
  expect(screen.getByText("Loading...")).toBeInTheDocument();
  cleanup();
  showRoute("/login",user);
  expect(screen.getByText("Dashboard content")).toBeInTheDocument();
});
it("shows role-appropriate dashboard links and signs out only after success",async()=>{
  const route=showRoute("/dashboard/knowledge",user);
  expect(screen.getByText("Assistant content")).toBeInTheDocument();
  expect(screen.queryByRole("link",{name:"Knowledge Assistant"})).toBeNull();
  expect(screen.getByRole("button",{name:"Open assistant"})).toBeInTheDocument();
  expect(screen.getByRole("link",{name:"Classes"})).toBeInTheDocument();
  expect(screen.getByRole("link",{name:"Todo List"})).toBeInTheDocument();
  a.logout.mockRejectedValueOnce(new Error("offline"));
  fireEvent.click(screen.getByRole("button",{name:"Logout"}));
  await waitFor(()=>expect(console.error).toHaveBeenCalled());
  expect(route.setUser).not.toHaveBeenCalled();
  a.logout.mockResolvedValueOnce(response(null));
  fireEvent.click(screen.getByRole("button",{name:"Logout"}));
  await waitFor(()=>expect(route.setUser).toHaveBeenCalledWith(null));
  cleanup();
  showRoute("/dashboard",{...user,role:"TEACHER"});
  expect(screen.queryByRole("link",{name:"Classes"})).toBeNull();
  expect(screen.getByRole("link",{name:"Todo List"})).toBeInTheDocument();
  cleanup();
  showRoute("/dashboard",{...user,role:"ADMIN"});
  expect(screen.queryByRole("link",{name:"Todo List"})).toBeNull();
  expect(screen.queryByRole("link",{name:"Classes"})).toBeNull();
});
it("validates login, handles invalid profile, and updates the authenticated account",async()=>{
  const route=showRoute("/login",null);
  const form=route.container.querySelector("form")!;
  const inputs=form.querySelectorAll("input");
  expect(screen.getByRole("button",{name:"Login"})).toBeDisabled();
  fireEvent.change(inputs[0],{target:{value:"a@example.test"}});
  fireEvent.change(inputs[1],{target:{value:"Password123!"}});
  a.login.mockResolvedValue(response(null));a.getCurrentUser.mockResolvedValueOnce(response({}));
  fireEvent.submit(form);
  await screen.findByText(/Incorrect username or password/);
  a.getCurrentUser.mockResolvedValueOnce(response(user));
  fireEvent.submit(form);
  await waitFor(()=>expect(route.setUser).toHaveBeenCalledWith(user));
});
it("checks required registration inputs, password rules and server error recovery",async()=>{
  const route=showRoute("/register",null);
  const form=route.container.querySelector("form")!;
  fireEvent.submit(form);
  expect(screen.getByText("First name is required")).toBeInTheDocument();
  expect(screen.getByText("Last name is required")).toBeInTheDocument();
  expect(screen.getByText("Email is required")).toBeInTheDocument();
  expect(screen.getByText("Password must be at least 8 characters")).toBeInTheDocument();
  expect(screen.getByText("You must choose a role")).toBeInTheDocument();
  const fields=form.querySelectorAll("input");
  for(const [index,value] of (["bad","A","B","password","different"].entries())) fireEvent.change(fields[index],{target:{value}});
  fireEvent.click(screen.getByRole("radio",{name:"Student"}));
  fireEvent.submit(form);
  expect(screen.getByText("Invalid email address")).toBeInTheDocument();
  expect(screen.getByText(/Password must include uppercase/)).toBeInTheDocument();
  expect(screen.getByText("Passwords do not match")).toBeInTheDocument();
  fireEvent.change(fields[0],{target:{value:"a@example.test"}});
  fireEvent.change(fields[3],{target:{value:"Password1!"}});
  fireEvent.change(fields[4],{target:{value:"Password1!"}});
  a.register.mockRejectedValueOnce(new Error("bad"));
  fireEvent.submit(form); await screen.findByText(/Registration failed/);
  a.register.mockResolvedValueOnce(response(null));
  fireEvent.submit(form); await screen.findByRole("heading",{name:"Login"});
  expect(a.register).toHaveBeenLastCalledWith({email:"a@example.test",firstName:"A",lastName:"B",role:"STUDENT",password:"Password1!"});
});
