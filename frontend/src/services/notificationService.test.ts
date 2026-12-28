import { afterEach, beforeEach, expect, it, vi } from "vitest";
import api from "../api/axios";
import type { CreateNotificationInput } from "../components/notifications/types";
vi.mock("../api/axios",()=>({default:{get:vi.fn(),post:vi.fn(),patch:vi.fn(),delete:vi.fn()}}));
const m=vi.mocked(api);
const input:CreateNotificationInput={title:"News",message:"Training",type:"ANNOUNCEMENT",audienceType:"USER",targetUserId:7};
const sent={id:5,...input,createdAt:"2026-12-01",targetClassId:null,targetRole:null,recipientCount:1,readCount:0};
beforeEach(()=>{vi.resetModules();vi.resetAllMocks();});
afterEach(()=>vi.unstubAllEnvs());
it("uses live P3 endpoints and converts timestamps for inbox and sent notifications",async()=>{
  vi.stubEnv("VITE_USE_MOCK","false");
  const n=await import("./notificationService");
  m.get.mockResolvedValueOnce({data:[{id:1,createdAt:"2026-12-01"}]});
  expect((await n.getInbox())[0].createdAt).toBeInstanceOf(Date);
  expect(m.get).toHaveBeenCalledWith("/notifications");
  m.get.mockResolvedValueOnce({data:{count:3}});
  expect(await n.getUnreadCount()).toBe(3);
  expect(m.get).toHaveBeenCalledWith("/notifications/unread-count");
  m.patch.mockResolvedValue({data:null});
  await n.markRead(5);expect(m.patch).toHaveBeenCalledWith("/notifications/5/read");
  await n.markAllRead();expect(m.patch).toHaveBeenCalledWith("/notifications/read-all");
  m.get.mockResolvedValueOnce({data:[sent]});
  expect((await n.getSent())[0].createdAt).toBeInstanceOf(Date);
  m.post.mockResolvedValueOnce({data:sent});
  expect((await n.createNotification(input)).id).toBe(5);
  expect(m.post).toHaveBeenCalledWith("/notifications",input);
  m.delete.mockResolvedValue({data:null});
  await n.deleteNotification(5);expect(m.delete).toHaveBeenCalledWith("/notifications/5");
});
it("turns structured and transport errors into useful messages",async()=>{
  const n=await import("./notificationService");
  for(const [failure,message] of [
    [{isAxiosError:true,response:{data:{message:"Denied"},status:403}},"Denied"],
    [{isAxiosError:true,response:{data:{fieldErrors:{title:"Required"}},status:400}},"Required"],
    [{isAxiosError:true,response:{status:503}},"Request failed (503)"],
    [{isAxiosError:true},"Request failed (network error)"],
    [new Error("Offline"),"Offline"],["unexpected","Request failed"]
  ] as const) {
    m.get.mockRejectedValueOnce(failure);
    await expect(n.getInbox()).rejects.toThrow(message);
  }
});
it("operates the original explicit offline mock without calling P3",async()=>{
  vi.stubEnv("VITE_USE_MOCK","true");
  const n=await import("./notificationService");
  expect(await n.getUnreadCount()).toBeGreaterThan(0);
  const initial=await n.getInbox();
  const unread=initial.find(item=>!item.read)!;
  await n.markRead(unread.id);
  expect((await n.getInbox()).find(item=>item.id===unread.id)?.read).toBe(true);
  await n.markAllRead();expect(await n.getUnreadCount()).toBe(0);
  const first=await n.createNotification(input);expect(first.recipientCount).toBe(1);
  const second=await n.createNotification({...input,audienceType:"ALL",targetUserId:undefined,targetClassId:7,targetRole:"STUDENT"});expect(second.recipientCount).toBe(20);
  expect((await n.getSent()).some(item=>item.id===second.id)).toBe(true);
  await n.deleteNotification(second.id);
  expect((await n.getSent()).some(item=>item.id===second.id)).toBe(false);
  expect(m.post).not.toHaveBeenCalled();
});
