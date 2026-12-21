import { afterEach, expect, it, vi } from "vitest";
import { exportReport, getStatus, getResult } from "./client";

afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers();});

it.each([[429,"RATE_LIMITED"],[409,"SYSTEM_BUSY"],[410,"SESSION_EXPIRED"]])("handles non-JSON HTTP %i", async (status,code)=>{
  vi.stubGlobal("fetch",async()=>new Response("gateway",{status}));
  await expect(getStatus("s")).rejects.toMatchObject({code,httpStatus:status});
});

it("never saves an HTML error page returned with HTTP 200 as a report",async()=>{
  vi.stubGlobal("fetch",async()=>new Response("<html/>",{headers:{"Content-Type":"text/html"}}));
  await expect(exportReport("s","docx")).rejects.toMatchObject({code:"INVALID_REPORT"});
});

it("bounds a hung result request",async()=>{
  vi.useFakeTimers();
  vi.stubGlobal("fetch",(_:string,{signal}:RequestInit)=>new Promise((_,reject)=>{
    signal?.addEventListener("abort",()=>reject(signal.reason));
  }));
  const check=expect(getResult("s")).rejects.toMatchObject({code:"REQUEST_TIMEOUT"});
  await vi.advanceTimersByTimeAsync(61000);
  await check;
},1000);

it.each([{status:"BOGUS"}, {session_id:"other"}, {manual_retry_count:-1},
  {progress:{completed_units:{},total_units:3}}])("rejects malformed or stale status %j",async override=>{
  vi.stubGlobal("fetch",async()=>Response.json({session_id:"s",status:"PROCESSING",manual_retry_count:0,...override}));
  await expect(getStatus("s")).rejects.toMatchObject({code:"INVALID_RESPONSE"});
});

it("passes the server's Retry-After interval to polling",async()=>{
  vi.stubGlobal("fetch",async()=>new Response(null,{status:429,headers:{"Retry-After":"12"}}));
  await expect(getStatus("s")).rejects.toMatchObject({retryAfterMs:12000});
});

it("rejects a v2 response on the standard v1 route to prevent a mismatched export",async()=>{
  vi.stubGlobal("fetch",async()=>Response.json({schema_version:"final_result_v2"}));
  await expect(getResult("s")).rejects.toMatchObject({code:"INVALID_RESPONSE"});
});

it("rejects HTML disguised as an octet-stream",async()=>{
  vi.stubGlobal("fetch",async()=>new Response("  <!doctype html><html>",{headers:{"Content-Type":"application/octet-stream"}}));
  await expect(exportReport("s","docx")).rejects.toMatchObject({code:"INVALID_REPORT"});
});

it("does not expire the session on contradictory gateway errors",async()=>{
  vi.stubGlobal("fetch",async()=>Response.json({error:{code:"SESSION_EXPIRED"}},{status:503}));
  await expect(getStatus("s")).rejects.toMatchObject({code:"INTERNAL_ERROR"});
});

it("does not show an API citation if its BLLD locator points to a different article",async()=>{
  vi.stubGlobal("fetch",async()=>Response.json({schema_version:"final_result_v1",citations:[
    {citation_id:"BLLD2019:art17",article:"18",document_name:"Bộ luật Lao động 2019",content:"Mẫu"},
  ]}));
  await expect(getResult("s")).rejects.toMatchObject({code:"INVALID_RESPONSE"});
});

it.each(["application/octet-stream","application/vnd.openxmlformats-officedocument.wordprocessingml.document"])(
  "rejects non-DOCX bytes even if served as %s",async type=>{
    vi.stubGlobal("fetch",async()=>new Response("%PDF-1.7",{headers:{"Content-Type":type}}));
    await expect(exportReport("s","docx")).rejects.toMatchObject({code:"INVALID_REPORT"});
  });

it("rejects a truncated DOCX before triggering the download",async()=>{
  vi.stubGlobal("fetch",async()=>new Response(new Uint8Array([80,75,3,4])));
  await expect(exportReport("s","docx")).rejects.toMatchObject({code:"INVALID_REPORT"});
});
