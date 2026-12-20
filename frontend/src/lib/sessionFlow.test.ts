import { describe, expect, it, vi } from "vitest";
import { SessionFlow } from "./sessionFlow";
import type { FinalResult, Role } from "../api/types";
import { ApiError } from "../api/client";
import fixture from "../../../backend/app/session/fixtures/mock_final_result_v1.json";

const file = new File(["fake"], "cùng tên.docx");
function rig() {
  const live = new Map<string, Role>();
  let next = 0;
  const api = {
    async createSession(role:Role, input:File) {
      if (input !== file) throw Error("lost file");
      const session_id = String(++next);
      live.set(session_id, role);
      return {session_id, status:"UPLOADED" as const, created_at:"2026-10-12T00:00:00Z"};
    },
    async getResult(session_id:string, _signal?:AbortSignal):Promise<FinalResult> {
      return {...fixture, session_id, role:live.get(session_id)} as FinalResult;
    },
    async endSession(session_id:string) {
      live.delete(session_id);
      return {session_id,status:"EXPIRED" as const,message:""};
    },
    async exportReport(id:string, _format?:"docx", _signal?:AbortSignal) {
      if (!live.has(id)) throw Error("expired");
      return new Blob([id]);
    }
  };
  const downloads:string[] = [];
  const flow = new SessionFlow(api, () => {}, (_, id) => downloads.push(id));
  return {flow, live, api, downloads};
}
async function started() {
  const ctx = rig();
  await ctx.flow.start("EMPLOYEE", file);
  await ctx.flow.complete("1");
  return ctx;
}

describe("one role per session", () => {
  it("deduplicates switch, replaces A → B → A atomically, exports only the active session", async () => {
    const {flow, live, downloads} = await started();
    await Promise.all([flow.switchRole("cl_0001"),flow.switchRole("cl_0001")]);
    await flow.export();
    expect(downloads).toEqual([]);
    expect([...live.values()]).toEqual(["EMPLOYEE","EMPLOYER"]);
    expect(flow.state.current?.data.role).toBe("EMPLOYEE");
    await flow.complete("2");
    expect(flow.state.current).toMatchObject({id:"2",role:"EMPLOYER",activeId:"cl_0001"});
    await flow.export();
    expect(downloads).toEqual(["2"]);
    await flow.switchRole("cl_0001");
    await flow.complete("3");
    expect([...live]).toEqual([["3","EMPLOYEE"]]);
    expect(flow.state.current?.data.session_id).toBe("3");
  });

  it("keeps old session on quota error or mismatched result, cleans failed target", async () => {
    const {flow, live, api} = await started();
    vi.spyOn(api, "createSession").mockRejectedValueOnce(new ApiError("QUOTA_EXCEEDED",429));
    await flow.switchRole(null);
    expect(flow.state.error).toContain("giới hạn");
    await flow.switchRole(null);
    vi.spyOn(api, "getResult").mockResolvedValueOnce(flow.state.current!.data);
    await flow.complete("2");
    expect(flow.state.current?.id).toBe("1");
    expect(flow.state.error).toContain("không khớp");
    expect([...live.keys()]).toEqual(["1"]);
  });

  it("handles a disappearing item and a new role with zero cards", async () => {
    const {flow,api} = await started();
    await flow.switchRole("cl_0001");
    const result = await api.getResult("2");
    vi.spyOn(api,"getResult").mockResolvedValueOnce({...result,risks:[]});
    await flow.complete("2");
    expect(flow.state.current?.activeId).toBeNull();
    expect(flow.state.info).toContain("vai mới");
  });

  it("deletes both sessions even when end beats the create response", async () => {
    const {flow,live} = await started();
    await Promise.all([flow.switchRole(null),flow.end()]);
    expect(live.size).toBe(0);
    expect(flow.state.current).toBeNull();
    expect(flow.state.pending).toBeNull();
  });

  it("ignores a result received after end and drops the file", async () => {
    const {flow,live} = await started();
    await flow.switchRole(null);
    await Promise.all([flow.complete("2"),flow.end()]);
    expect(live.size).toBe(0);
    expect(flow.state.current).toBeNull();
    expect(flow.state.pending).toBeNull();
  });

  it("cancels only the target, even if late progress completes", async () => {
    const {flow,live} = await started();
    await flow.switchRole("cl_0001");
    await flow.cancel("2", "Đã hủy");
    await flow.complete("2");
    expect([...live.keys()]).toEqual(["1"]);
    expect(flow.state.current?.role).toBe("EMPLOYEE");
    expect(flow.state.error).toBe("Đã hủy");
  });

  it("clears expired result on a rejected export", async () => {
    const {flow,api} = await started();
    vi.spyOn(api,"exportReport").mockRejectedValueOnce(new ApiError("SESSION_EXPIRED",410));
    await flow.export();
    expect(flow.state.current).toBeNull();
    expect(flow.state.error).toContain("hết hạn");
  });

  it("does not double-start a request or download after cancellation", async () => {
    const {flow,live} = rig();
    await Promise.all([flow.start("EMPLOYEE",file),flow.start("EMPLOYEE",file)]);
    expect([...live.keys()]).toEqual(["1"]);
    await flow.end();
    expect(live.size).toBe(0);
  });

  it("never downloads an export received after end", async () => {
    const {flow, downloads} = await started();
    await Promise.all([flow.export(),flow.end()]);
    expect(downloads).toEqual([]);
  });

  it("discloses incomplete server cleanup without retaining data", async () => {
    const {flow,api} = await started();
    vi.spyOn(api, "endSession").mockRejectedValueOnce(new ApiError("NETWORK_ERROR",0));
    await flow.end();
    expect(flow.state.error).toContain("xóa");
    expect(flow.state.current).toBeNull();
  });
});

describe("independent expiry and delayed cleanup", () => {
  it("expires only A when the second role is created at minute 59:59", async () => {
    const now = vi.spyOn(Date,"now").mockReturnValue(0);
    try {
      const {flow,live} = await started();
      now.mockReturnValue(3599000);
      await flow.switchRole(null);
      now.mockReturnValue(3600000);
      await flow.expire(60);
      expect([...live.keys()]).toEqual(["2"]);
      expect(flow.state.current).toBeNull();
      expect(flow.state.pending?.id).toBe("2");
      await flow.complete("2");
      expect(flow.state.current?.role).toBe("EMPLOYER");
      expect(flow.state.error).not.toContain("đang xử lý");
    } finally { now.mockRestore(); }
  });

  it("clears a stalled pending request at its own deadline and honors a manual retry", async () => {
    const now = vi.spyOn(Date,"now").mockReturnValue(100);
    try {
      const {flow,live} = rig();
      await flow.start("EMPLOYEE",file);
      now.mockReturnValue(59000);
      flow.retried("1");
      now.mockReturnValue(60100);
      await flow.expire(1);
      expect(flow.state.pending?.id).toBe("1");
      now.mockReturnValue(119000);
      await flow.expire(1);
      expect(flow.state.pending).toBeNull();
      expect(flow.state.error).toContain("hết hạn");
      expect(live.size).toBe(0);
    } finally { now.mockRestore(); }
  });

  it("retries old cleanup on end without keeping an old result or file", async () => {
    const {flow,live,api} = await started();
    await flow.switchRole(null);
    vi.spyOn(api,"endSession").mockRejectedValueOnce(new ApiError("NETWORK_ERROR",0));
    await flow.complete("2");
    expect(flow.state.error).toContain("xóa");
    expect(flow.state.current?.id).toBe("2");
    await flow.end();
    expect(live.size).toBe(0);
    expect(flow.state.current).toBeNull();
    expect(flow.state.error).toBe("");
  });

  it("retries cleanup on reconnect without touching a new review", async () => {
    const {flow,live,api} = await started();
    vi.spyOn(api,"endSession").mockRejectedValueOnce(new ApiError("NETWORK_ERROR",0));
    await flow.end();
    await flow.start("EMPLOYEE",file);
    await flow.retryCleanup();
    expect([...live.keys()]).toEqual(["2"]);
    expect(flow.state.pending?.id).toBe("2");
    expect(flow.state.error).toBe("");
  });

  it("reports uncertain cleanup until late POST and DELETE resolve", async () => {
    const {flow,live} = rig();
    const pending = flow.start("EMPLOYEE",file);
    const ending = flow.end();
    expect(flow.state.error).toContain("xóa");
    await Promise.all([pending,ending]);
    expect(flow.state.error).toBe("");
    expect(live.size).toBe(0);
  });

  it("aborts outstanding result and export reads when their sessions end", async () => {
    const {flow,api} = await started();
    const results = vi.spyOn(api,"getResult");
    const exports = vi.spyOn(api,"exportReport");
    await Promise.all([flow.export(),flow.end()]);
    expect(exports.mock.calls[0][2]?.aborted).toBe(true);
    await flow.start("EMPLOYER",file);
    await Promise.all([flow.complete("2"),flow.end()]);
    expect(results.mock.calls[0][1]?.aborted).toBe(true);
  });

  it("accepts no malformed deletion confirmation as successful", async () => {
    const {flow,api,live} = await started();
    vi.spyOn(api,"endSession").mockResolvedValueOnce({session_id:"other",status:"EXPIRED",message:""});
    await flow.end();
    expect(flow.state.error).toContain("xóa");
    await flow.retryCleanup();
    expect(live.size).toBe(0);
  });

  it("keeps warning if cancelled POST lost its response", async () => {
    const {flow,api} = rig();
    vi.spyOn(api,"createSession").mockRejectedValueOnce(new ApiError("NETWORK_ERROR",0));
    await Promise.all([flow.start("EMPLOYEE",file), flow.end()]);
    expect(flow.state.error).toContain("xóa");
    expect(flow.state.pending).toBeNull();
  });
});
