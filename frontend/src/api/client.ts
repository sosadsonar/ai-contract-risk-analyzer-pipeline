// Lớp gọi API duy nhất của frontend. UI chỉ import từ đây, không gọi fetch trực tiếp.
// VITE_USE_MOCK=true (chỉ khi chạy dev) → dùng mock.ts; false → gọi backend thật qua proxy /api.
import { conflictingLocator } from "../lib/display";
import * as mock from "./mock";
import type {
  CreateSessionResponse, EndSessionResponse, ErrorResponse, FinalResult, Role, StatusResponse,
} from "./types";

export class ApiError extends Error {
  constructor(public code: string, public httpStatus: number, public retryable = false, public retryAfterMs = 0) {
    super(code);
  }
}

const draftView = import.meta.env.MODE === "draft";
export const USE_MOCK = import.meta.env.DEV && import.meta.env.VITE_USE_MOCK === "true";
const BASE = "/api/v1";

function retryDelay(header: string | null) {
  if (!header) return 0;
  const ms = /^\d+$/.test(header) ? Number(header) * 1000 : Date.parse(header) - Date.now();
  return Number.isFinite(ms) ? Math.min(2_147_483_647, Math.max(0, ms)) : 0;
}

// Keep the timeout active while reading the body, including a stalled export.
async function request<T>(path: string, init: RequestInit, decode: (res: Response) => Promise<T>): Promise<T> {
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timer = setTimeout(abort, 60_000);
  init.signal?.addEventListener("abort", abort);
  if (init.signal?.aborted) abort();
  try {
    const res = await fetch(BASE + path, {...init,signal:controller.signal});
    if (!res.ok) {
      const body = (await res.json().catch(() => null)) as ErrorResponse | null;
      const fallback = res.status === 429 ? "RATE_LIMITED" : res.status === 409 ? "SYSTEM_BUSY"
        : res.status === 410 && init.method !== "DELETE" && path !== "/sessions" ? "SESSION_EXPIRED" : "INTERNAL_ERROR";
      const code = body?.error?.code;
      const conflict = (code === "SESSION_EXPIRED" && res.status !== 410) ||
        (code === "SESSION_NOT_FOUND" && res.status !== 404);
      throw new ApiError(!conflict && typeof code === "string" && code ? code : fallback, res.status,
        body?.error?.retryable === true, retryDelay(res.headers.get("Retry-After")));
    }
    return await decode(res);
  } catch (error) {
    if (controller.signal.aborted) throw new ApiError(init.signal?.aborted ? "CANCELLED" : "REQUEST_TIMEOUT", 0, true);
    if (error instanceof ApiError) throw error;
    if (error instanceof SyntaxError) throw new ApiError("INVALID_RESPONSE", 0);
    throw new ApiError("NETWORK_ERROR", 0, true);
  } finally {
    clearTimeout(timer);
    init.signal?.removeEventListener("abort", abort);
  }
}

function json<T>(path: string, init: RequestInit = {}): Promise<T> {
  return request(path, init, res => res.json());
}

function checkedStatus(id: string, value: StatusResponse): StatusResponse {
  const p = value?.progress;
  if (value?.session_id !== id ||
      !["UPLOADED","VALIDATING","PROCESSING","REJECTED","FAILED","COMPLETED","EXPIRED"].includes(value.status) ||
      !Number.isSafeInteger(value.manual_retry_count) || value.manual_retry_count < 0 ||
      (value.stage != null && typeof value.stage !== "string") ||
      (value.error_code != null && typeof value.error_code !== "string") ||
      (p != null && (!Number.isSafeInteger(p.total_units) || !Number.isSafeInteger(p.completed_units) ||
        p.completed_units < 0 || p.completed_units > p.total_units))) {
    throw new ApiError("INVALID_RESPONSE", 200);
  }
  return value;
}

export interface RuntimeInfo {
  mode: "sample" | "fake" | "local" | "gemini";
  ttl_minutes: number;
}

export async function getRuntimeInfo(signal?: AbortSignal): Promise<RuntimeInfo | null> {
  if (USE_MOCK) return null;
  const info = await json<RuntimeInfo>("/runtime-info", {signal,cache:"no-store"});
  return ["sample","fake","local","gemini"].includes(info?.mode) &&
    Number.isSafeInteger(info.ttl_minutes) && info.ttl_minutes > 0 ? info : null;
}

export type UploadReceipt = CreateSessionResponse & { replayed?: boolean };

export function createSession(role: Role | null, file: File, key?: string, analysisDate?: string): Promise<UploadReceipt> {
  if (USE_MOCK) return mock.createSession(role, file);
  const form = new FormData();
  if (role) form.append("role", role); // thiếu role → backend trả 400 ROLE_REQUIRED
  if (analysisDate && /^\d{4}-\d{2}-\d{2}$/.test(analysisDate)) {
    form.append("analysis_date", analysisDate);
  }
  form.append("file", file);
  const headers = key ? {"Idempotency-Key":key} : undefined;
  return request("/sessions", {method:"POST", body:form, headers}, async res => {
    if (res.status !== 201) throw new ApiError("INVALID_RESPONSE",res.status);
    const receipt: CreateSessionResponse = await res.json();
    return {...receipt, replayed:res.headers.get("Idempotency-Replayed") === "true"};
  });
}

export const getStatus = (id: string, signal?: AbortSignal): Promise<StatusResponse> =>
  USE_MOCK ? mock.getStatus(id) : json<StatusResponse>(`/sessions/${id}/status`, {signal,cache:"no-store"}).then(value => checkedStatus(id, value));

export async function getResult(id: string, signal?: AbortSignal): Promise<FinalResult> {
  if (USE_MOCK) return mock.getResult(id);
  const data = await json<FinalResult>(`/sessions/${id}/result${draftView ? "?view=draft" : ""}`, {signal,cache:"no-store"});
  if ((!draftView && data?.schema_version === "final_result_v2") ||
      (Array.isArray(data?.citations) && data.citations.some(c => !c || conflictingLocator(c)))) {
    throw new ApiError("INVALID_RESPONSE",200);
  }
  return data;
}

export const retry = (id: string): Promise<StatusResponse> =>
  USE_MOCK ? mock.retry(id) : json<StatusResponse>(`/sessions/${id}/retry`, { method: "POST" }).then(value => checkedStatus(id, value));

export const endSession = (id: string): Promise<EndSessionResponse> =>
  USE_MOCK ? mock.endSession(id) : json(`/sessions/${id}`, { method: "DELETE" });

// Check the OOXML container without decompressing the contract in the browser.
// ZIP ends with a 22-byte directory record and at most 65,535 bytes of comment.
async function looksLikeDocx(blob: Blob) {
  if (blob.size < 22 || await blob.slice(0,4).text() !== "PK\x03\x04") return false;
  const tail = new DataView(await blob.slice(-65557).arrayBuffer());
  for (let i=tail.byteLength-22; i>=0; i--) {
    if (tail.getUint32(i,true) !== 0x06054b50 || i+22+tail.getUint16(i+20,true) !== tail.byteLength) continue;
    const start = tail.getUint32(i+16,true);
    const end = start + tail.getUint32(i+12,true);
    if (end !== blob.size-tail.byteLength+i) continue;
    const directory = await blob.slice(start,end).text();
    return directory.includes("[Content_Types].xml") && directory.includes("word/document.xml");
  }
  return false;
}

export async function exportReport(id: string, format: "docx" | "pdf", signal?: AbortSignal): Promise<Blob> {
  if (USE_MOCK) return mock.exportReport(format);
  return request(`/sessions/${id}/export?format=${format}${draftView ? "&view=draft" : ""}`, {signal,cache:"no-store"}, async res => {
    const blob = await res.blob();
    const type = blob.type.split(";")[0];
    const expected = format === "pdf" ? "application/pdf" : "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
    const valid = format === "docx" ? await looksLikeDocx(blob) : await blob.slice(0,5).text() === "%PDF-";
    if (!valid || (type && type !== expected && type !== "application/octet-stream")) {
      throw new ApiError("INVALID_REPORT", res.status);
    }
    return blob;
  });
}
