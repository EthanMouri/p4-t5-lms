import { afterEach, beforeEach, expect, it, vi } from "vitest";
const state=vi.hoisted(()=>({call:vi.fn(), refresh:vi.fn(), use:vi.fn(), create:vi.fn()}));
vi.mock("axios",()=>({default:{create:state.create}}));
beforeEach(()=>{
  vi.resetModules(); vi.clearAllMocks();
  state.create.mockReset().mockImplementationOnce((options)=>Object.assign(state.call,{
    defaults:{baseURL:options.baseURL,proxy:false},interceptors:{response:{use:state.use}}
  })).mockReturnValueOnce({post:state.refresh});
});
afterEach(()=>vi.unstubAllEnvs());
async function load(baseURL?:string) {
  vi.stubEnv("VITE_API_URL",baseURL);
  return import("./axios");
}
it.each([["", "/api"],["/relative","/relative"],["http://localhost:8080","http://localhost:8080"],["https://example.test","https://example.test"],["//example.test","/api"],["ftp://example.test","/api"]])("resolves %s base URL",async(base,expected)=>{
  const result=await load(base);
  expect(result.default.defaults.baseURL).toBe(expected);
});
it("passes ordinary responses through and refuses invalid refresh requests",async()=>{
  await load("/api");
  const [success,rejection]=state.use.mock.calls[0];
  expect(success("response")).toBe("response");
  for(const error of [{},{config:{}},{config:{},response:{status:403}},{config:{_retry:true},response:{status:401}},
    {config:{url:"/auth/login"},response:{status:401}},{config:{url:"/auth/refresh"},response:{status:401}}]){
    await expect(rejection(error)).rejects.toBe(error);
  }
  expect(state.refresh).not.toHaveBeenCalled();
});
it("shares one in-flight refresh and retries original requests with their own options",async()=>{
  await load("/api");
  const reject=state.use.mock.calls[0][1];
  let resolve!:()=>void;
  state.refresh.mockReturnValueOnce(new Promise<void>(r=>{resolve=r;}));
  state.call.mockResolvedValue("retried");
  const e1={config:{url:"/v1/ask",baseURL:"/custom"},response:{status:401}};
  const e2={config:{url:"/v1/documents"},response:{status:401}};
  const a=reject(e1); const b=reject(e2);
  expect(state.refresh).toHaveBeenCalledTimes(1);
  expect(state.refresh).toHaveBeenCalledWith("/auth/refresh",undefined,{baseURL:"/custom",proxy:false});
  resolve();
  expect(await a).toBe("retried");expect(await b).toBe("retried");
  expect(state.call).toHaveBeenCalledWith({...e1.config,_retry:true});
  state.refresh.mockResolvedValueOnce(undefined);
  await reject({config:{},response:{status:401}});
  expect(state.refresh).toHaveBeenLastCalledWith("/auth/refresh",undefined,{baseURL:"/api",proxy:false});
});
it("preserves the original error if login refresh fails",async()=>{
  await load();
  state.refresh.mockRejectedValueOnce(new Error("refresh failed"));
  const error={config:{url:"/v1/ask"},response:{status:401}};
  await expect(state.use.mock.calls[0][1](error)).rejects.toBe(error);
});
