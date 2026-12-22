import { afterEach, expect, it, vi } from "vitest";
import * as api from "../api/client";
import { SessionFlow } from "./sessionFlow";
import fixture from "../../../backend/app/session/fixtures/mock_final_result_v1.json";

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

const file = new File(["synthetic"], "test.pdf");
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const lost = () => { throw new TypeError("offline"); };
const accepted = (id:string, replay = false) => () => Response.json({
  session_id:id, status:"UPLOADED", created_at:"2026-12-21T00:00:00Z",
}, {status:201,headers:replay ? {"Idempotency-Replayed":"true"} : {}});
const ended = (id:string) => () => Response.json({session_id:id,status:"EXPIRED",message:""});

// Exercise SessionFlow and the real multipart client together, replacing only HTTP.
function transport(...replies: Array<() => Response>) {
  const keys: (string|null)[] = [];
  const paths: string[] = [];
  vi.stubGlobal("fetch", async (url:string, init:RequestInit) => {
    paths.push((init.method ?? "GET") + " " + url);
    if (init.body instanceof FormData) keys.push(new Headers(init.headers).get("Idempotency-Key"));
    return replies.shift()!();
  });
  return {keys, paths, flow:new SessionFlow(api,()=>{},()=>{})};
}

it("reuses one private key through lost and busy responses until the original session is recovered",async()=>{
  const {flow,keys,paths} = transport(lost,()=>Response.json({error:{code:"SYSTEM_BUSY"}},{status:409}),
    accepted("a",true),ended("a"),accepted("b"));
  await flow.start("EMPLOYEE",file);
  expect(paths).toHaveLength(1);
  expect(flow.state.error).toContain("xóa");
  await flow.start("EMPLOYEE",file);
  await flow.start("EMPLOYEE",file);
  expect(keys[0]).toMatch(uuid);
  expect(keys).toEqual([keys[0],keys[0],keys[0]]);
  expect(flow.state.pending?.id).toBe("a");
  expect(flow.state.error).toBe("");
  await flow.end();
  expect(paths.at(-1)).toBe("DELETE /api/v1/sessions/a");
  await flow.start("EMPLOYEE",file);
  expect(keys[3]).toMatch(uuid);
  expect(keys[3]).not.toBe(keys[0]);
});

it("separates the roles and deletes the old session only after the replayed switch completes",async()=>{
  const result = (session_id:string,role:string) => () => Response.json({...fixture,session_id,role});
  const {flow,keys,paths} = transport(accepted("a"),result("a","EMPLOYEE"),lost,
    accepted("b",true), result("b","EMPLOYER"),ended("a"));
  await flow.start("EMPLOYEE",file);
  await flow.complete("a");
  await flow.switchRole(null);
  expect(flow.state.current?.id).toBe("a");
  await flow.switchRole(null);
  expect(keys[1]).toMatch(uuid);
  expect(keys[1]).not.toBe(keys[0]);
  expect(keys[2]).toBe(keys[1]);
  await flow.complete("b");
  expect(paths.at(-1)).toBe("DELETE /api/v1/sessions/a");
  expect(flow.state.current?.id).toBe("b");
  expect(flow.state.error).toBe("");
});

it("expires the retained selection and cannot reuse its lost receipt after expiry",async()=>{
  const now = vi.spyOn(Date,"now").mockReturnValue(0);
  const {flow,keys} = transport(lost,accepted("b"));
  await flow.start("EMPLOYEE",file);
  now.mockReturnValue(60001);
  await flow.expire(1);
  expect(flow.state.selection).toBeNull();
  await flow.start("EMPLOYEE",file);
  expect(keys[1]).not.toBe(keys[0]);
  expect(flow.state.error).toContain("xóa");
});

it("does not claim cleanup if a retry created a new session without a replay receipt",async()=>{
  const {flow,keys} = transport(lost,accepted("b"),ended("b"));
  await flow.start("EMPLOYEE",file);
  await flow.start("EMPLOYEE",file);
  expect(keys[1]).toMatch(uuid);
  await flow.end();
  expect(flow.state.error).toContain("xóa");
});

it("never reuses a lost upload key across file, role or explicit discard",async()=>{
  const {flow,keys} = transport(lost,lost,lost,lost);
  await flow.start("EMPLOYEE",file);
  flow.discardSelection();
  await flow.start("EMPLOYEE",file);
  await flow.start("EMPLOYER",file);
  await flow.start("EMPLOYER",new File(["different"], file.name));
  expect(new Set(keys).size).toBe(4);
});

it("deletes a late replay after End without reopening the session or keeping a false alarm",async()=>{
  const {flow,paths} = transport(lost,accepted("a",true),ended("a"));
  await flow.start("EMPLOYEE",file);
  await Promise.all([flow.start("EMPLOYEE",file),flow.end()]);
  expect(paths.at(-1)).toBe("DELETE /api/v1/sessions/a");
  expect(flow.state).toMatchObject({pending:null,selection:null,error:""});
});

it("retires a key after an explicit expiry and starts fresh on the next deliberate submit",async()=>{
  const {flow,keys} = transport(lost,()=>Response.json({error:{code:"SESSION_EXPIRED"}},{status:410}),accepted("c"));
  await flow.start("EMPLOYEE",file);
  await flow.start("EMPLOYEE",file);
  expect(flow.state.error).not.toContain("xóa");
  await flow.start("EMPLOYEE",file);
  expect(keys[2]).not.toBe(keys[1]);
});

it("keeps the original key through unreadable receipts and generic gateway errors",async()=>{
  const {flow,keys} = transport(()=>Response.json({session_id:"..",status:"UPLOADED"},{status:201}),
    ()=>new Response("gateway",{status:410}),accepted("c",true));
  await flow.start("EMPLOYEE",file);
  expect(flow.state.selection?.file).toBe(file);
  await flow.start("EMPLOYEE",file);
  expect(flow.state.error).toContain("xóa");
  await flow.start("EMPLOYEE",file);
  expect(keys).toEqual([keys[0],keys[0],keys[0]]);
  expect(flow.state.error).toBe("");
});

it("offers an explicit exit after a conflicting receipt instead of advising another blind replay",async()=>{
  const {flow,keys} = transport(lost,()=>Response.json({error:{code:"IDEMPOTENCY_CONFLICT"}},{status:409}));
  await flow.start("EMPLOYEE",file);
  await flow.start("EMPLOYEE",file);
  expect(keys[0]).toBe(keys[1]);
  expect(flow.state.error).toContain("chọn lại tệp");
  expect(flow.state.error).toContain("xóa");
  expect(flow.state.pending).toBeNull();
});

it("keeps a failed upload deadline and never replays an employee key for the employer", async () => {
  const now = vi.spyOn(Date, "now").mockReturnValue(0);
  const {flow, keys} = transport(lost, accepted("new"));
  await flow.start("EMPLOYEE", file);
  now.mockReturnValue(59000);
  flow.selectRole("EMPLOYER");
  expect(flow.state.selection).toEqual({file, role:"EMPLOYER", accessed:0});
  await flow.start("EMPLOYER", file);
  expect(keys[1]).toMatch(uuid);
  expect(keys[1]).not.toEqual(keys[0]);
  expect(flow.state.pending?.role).toBe("EMPLOYER");
  expect(flow.state.error).toContain("xóa");
});
