import { ApiError, type UploadReceipt } from "../api/client";
import type { EndSessionResponse, FinalResult, Role } from "../api/types";
import { matchingClause, matchesSession, type RiskFilter } from "./riskView";
import { messageFor } from "./messages";

interface Api {
  createSession(role: Role, file: File, key?: string, analysisDate?: string): Promise<UploadReceipt>;
  getResult(id: string, signal?: AbortSignal): Promise<FinalResult>;
  endSession(id: string): Promise<EndSessionResponse>;
  exportReport(id: string, format: "docx" | "pdf", signal?: AbortSignal): Promise<Blob>;
}
type Request = { role: Role; file: File; id: string; accessed: number; analysisDate?: string };
type Current = Request & { data: FinalResult; activeId: string | null; filter: RiskFilter };
type Pending = Request & { previousDigest?: Promise<string | null> };
type Attempt = {key?: string; role: Role; recovering: boolean};

function uploadKey() {
  // randomUUID requires a secure context. getRandomValues also works on local HTTP.
  if (!globalThis.crypto?.getRandomValues) return undefined;
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes,b => b.toString(16).padStart(2,"0")).join("");
  return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join("-");
}

// Only the digest survives expiry of the previous role, never its text or legal findings.
async function documentDigest(text: string): Promise<string | null> {
  try {
    const bytes = await crypto.subtle.digest("SHA-256",new TextEncoder().encode(text));
    return Array.from(new Uint8Array(bytes)).join(",");
  } catch {
    return null; // Web Crypto may be unavailable on a mobile device over plain HTTP.
  }
}
export interface FlowState {
  selection: Pick<Request,"role" | "file" | "accessed"> | null;
  readError: string;
  deleting: boolean;
  canRetryCleanup: boolean;
  current: Current | null;
  pending: Pending | null;
  exporting: boolean;
  error: string;
  info: string;
}
export const initialState: FlowState = {
  current: null, pending: null, selection: null, exporting: false, deleting: false,
  canRetryCleanup: false, readError: "", error: "", info: "",
};
export const mismatch = "Kết quả không khớp với phiên, vai hoặc dữ liệu nguồn.";
const reason = (e: unknown) => messageFor(e instanceof ApiError ? e.code : null);

// Object identity invalidates late responses even if the user has started a new review.
export class SessionFlow {
  state = initialState;
  private problem = "";
  private creating?: Attempt;
  private recovery?: { key: string; role: Role };
  private unresolved = 0;
  private readonly cleanupIds = new Set<string>();
  private readonly deleting = new Map<string, Promise<void>>();
  private readonly reads = new Map<string, AbortController>();
  constructor(
    private api: Api,
    private render: (next: FlowState) => void,
    private download: (content: Blob, id: string, role: Role, format?: "docx" | "pdf") => void,
  ) {}

  private update(changes: Partial<FlowState>) {
    if (changes.error !== undefined) this.problem = changes.error;
    const warning = this.unresolved || this.cleanupIds.size
      ? "Chưa xác nhận được việc xóa dữ liệu phiên trên máy chủ." : "";
    const error = [this.problem, warning].filter(Boolean).join(" ");
    const deleting = this.deleting.size > 0;
    this.state = { ...this.state, ...changes, error, deleting, canRetryCleanup: !deleting && this.cleanupIds.size > 0 };
    this.render(this.state);
  }

  // Keep only IDs for failed deletes. A reconnect or another explicit end retries them.
  private remove(id: string): Promise<void> {
    this.reads.get(id)?.abort();
    this.reads.delete(id);
    const inflight = this.deleting.get(id);
    if (inflight) return inflight;
    const operation = this.api.endSession(id).then(
      response => {
        if (response?.session_id === id && response.status === "EXPIRED") this.cleanupIds.delete(id);
        else this.cleanupIds.add(id);
      },
      e => {
        if (e instanceof ApiError && (
          (e.httpStatus === 404 && e.code === "SESSION_NOT_FOUND") ||
          (e.httpStatus === 410 && e.code === "SESSION_EXPIRED")
        )) this.cleanupIds.delete(id);
        else this.cleanupIds.add(id);
      },
    ).finally(() => {
      this.deleting.delete(id);
      this.update({});
    });
    this.deleting.set(id,operation);
    this.update({});
    return operation;
  }

  retryCleanup() {
    return Promise.all([...this.cleanupIds].map(id => this.remove(id)));
  }

  retried(id: string) {
    const { pending } = this.state;
    if (pending?.id === id) this.update({pending:{...pending, accessed:Date.now()}});
  }

  expire(minutes: number) {
    const { current, pending, selection } = this.state;
    const cutoff = Date.now() - minutes * 60_000;
    if (selection && selection.accessed <= cutoff) {
      this.recovery = undefined;
      this.update({selection:null,error:"Đã bỏ tệp sau thời gian chờ. Hãy chọn lại tệp."});
      return;
    }
    const expireCurrent = current && current.accessed <= cutoff;
    const expirePending = pending && pending.accessed <= cutoff;
    if (!expireCurrent && !expirePending) return;
    const ids = [];
    if (expireCurrent) {
      this.recovery = undefined;
      ids.push(current.id);
    }
    if (expirePending) {
      if (pending.id) ids.push(pending.id);
      else this.detachUpload();
    }
    this.update({
      current:expireCurrent ? null : current,
      pending:expirePending ? null : pending,
      exporting:expireCurrent ? false : this.state.exporting,
      info:"",
      error:expireCurrent && pending && !expirePending
        ? "Phiên của vai trước đã hết hạn. Phiên mới vẫn đang xử lý."
        : "Phiên đã hết hạn.",
    });
    return Promise.all(ids.map(id => this.remove(id)));
  }

  private detachUpload() {
    if (!this.creating) return;
    this.creating = undefined;
    this.unresolved++;
  }

  // Browsing the role options neither submits nor resets the file retention deadline.
  selectRole(role: Role) {
    const {selection} = this.state;
    if (selection && selection.role !== role) this.update({selection:{...selection,role}, error:""});
  }

  discardSelection() {
    if (this.state.selection) {
      this.recovery = undefined;
      this.update({selection:null,error:""});
    }
  }

  start(role: Role, file: File, analysisDate?: string) {
    if (!this.state.current && !this.state.pending) return this.create(role, file, analysisDate);
  }

  switchRole(activeId: string | null, filter: RiskFilter = "ALL") {
    const { current, pending, exporting } = this.state;
    if (!current || pending || exporting) return;
    if (!current.file) return this.update({error:"Hãy kết thúc phiên và chọn lại tệp hợp đồng."});
    this.update({current:{...current, activeId, filter}});
    return this.create(current.role === "EMPLOYEE" ? "EMPLOYER" : "EMPLOYEE", current.file, current.analysisDate);
  }

  reanalyzeWithDate(analysisDate: string | undefined, activeId: string | null = null, filter: RiskFilter = "ALL") {
    const { current, pending, exporting } = this.state;
    if (!current || pending || exporting) return;
    if (!current.file) return this.update({error:"Hãy kết thúc phiên và chọn lại tệp hợp đồng."});
    this.update({current:{...current, activeId, filter}});
    return this.create(current.role, current.file, analysisDate);
  }

  private create(role: Role, file: File, analysisDate?: string) {
    // Only the token is captured after POST. A cancelled upload can still supply
    // its new ID for deletion without keeping the old request in the UI.
    const {selection,current} = this.state;
    const same = current ? current.file === file && current.role !== role
      : selection?.file === file && selection.role === role;
    const retryKey = same && this.recovery?.role === role ? this.recovery.key : undefined;
    this.recovery = undefined;
    const token = this.creating = {role,key:retryKey ?? uploadKey(),recovering:!!retryKey};
    const previousDigest = this.state.current ? documentDigest(this.state.current.data.canonical_text) : undefined;
    this.update({selection:null, readError:"", pending: {role,file,id:"",accessed:Date.now(),previousDigest,analysisDate}, error:"", info:""});
    const req = analysisDate
      ? this.api.createSession(role, file, token.key, analysisDate)
      : this.api.createSession(role, file, token.key);
    return req.then(
      response => this.created(token,response),
      e => this.creationFailed(token,e),
    );
  }

  private async created(token: Attempt, receipt: UploadReceipt) {
    const id = receipt?.session_id;
    if (receipt?.status !== "UPLOADED" || typeof id !== "string" || !/^[a-zA-Z0-9_-]+$/.test(id))
      return this.creationFailed(token,new ApiError("INVALID_RESPONSE",201));
    if (token !== this.creating) {
      if (id === this.state.current?.id || id === this.state.pending?.id) return;
      if (token.recovering && receipt.replayed) this.unresolved--;
      await this.remove(id);
      this.unresolved--;
      this.update({});
      return;
    }
    this.creating = undefined;
    const {pending,current} = this.state;
    if (!pending || id === current?.id || this.cleanupIds.has(id) || this.deleting.has(id)) {
      this.update({pending:null,error:mismatch});
      return;
    }
    // A new 201 without the replay header cannot account for an earlier lost POST.
    if (token.recovering && receipt.replayed) this.unresolved--;
    this.update({pending:{...pending,id,accessed:Date.now()}});
  }

  private creationFailed(token: Attempt, e: unknown) {
    const rejected = e instanceof ApiError && e.httpStatus >= 400 && e.httpStatus < 500;
    const retired = rejected && e.httpStatus === 410 && e.code === "SESSION_EXPIRED";
    if (token.recovering && retired) this.unresolved--;
    if (token !== this.creating) {
      if (rejected) this.unresolved--;
      this.update({});
      return;
    }
    this.creating = undefined;
    if (!rejected && !token.recovering) this.unresolved++;
    if (token.key && !retired && (!rejected || token.recovering)) {
      this.recovery = {key:token.key,role:token.role};
    }
    const {current,pending} = this.state;
    const selection = !current && pending ? {role:pending.role,file:pending.file,accessed:pending.accessed} : null;
    this.update({pending:null,selection,error:reason(e)});
  }

  async complete(id: string) {
    const { pending } = this.state;
    if (!id || pending?.id !== id || this.reads.has(id)) return;
    const request = new AbortController();
    this.reads.set(id,request);
    if (this.state.readError) this.update({readError:""});
    try {
      const data = await this.api.getResult(id,request.signal);
      if (pending !== this.state.pending) return;
      if (!matchesSession(data, id, pending.role)) return this.cancel(id, mismatch);
      const {previousDigest,...session} = pending;
      if (previousDigest && !this.state.current) {
        const [before,after] = await Promise.all([previousDigest,documentDigest(data.canonical_text)]);
        if (pending !== this.state.pending) return;
        if (!before || !after) return this.cancel(id,"Phiên trước đã hết hạn. Hãy chọn lại tệp để đối chiếu văn bản.");
        if (before !== after) return this.cancel(id,mismatch);
      }
      const {current} = this.state;
      if (current && current.data.canonical_text !== data.canonical_text) return this.cancel(id, mismatch);
      const old = current?.data.clauses.find(c => c.clause_id === current.activeId);
      const activeId = matchingClause(data, old);
      const info = old && !activeId
        ? "Khoản đang xem không có thẻ tương ứng ở vai mới." + (data.risks.length ? " Đang mở thẻ đầu tiên." : "")
        : "";
      this.update({current:{...session,data,activeId,filter:"ALL",accessed:Date.now()}, pending:null, info, error:""});
      if (current) return this.remove(current.id);
    } catch (e) {
      if (pending !== this.state.pending) return;
      if (e instanceof ApiError && (e.code === "SESSION_EXPIRED" || e.code === "SESSION_NOT_FOUND")) {
        return this.cancel(id, reason(e));
      }
      // A failed GET must not destroy the server result or repeat the POST.
      this.update({readError:reason(e)});
    } finally {
      if (this.reads.get(id) === request) this.reads.delete(id);
    }
  }

  async cancel(id: string, error = "") {
    if (this.state.pending?.id !== id) return;
    if (!id) this.detachUpload();
    this.update({pending:null, readError:"", error});
    if (id) await this.remove(id);
  }

  async export(format: "docx" | "pdf" = "docx") {
    const { current, pending, exporting } = this.state;
    if (pending || exporting || !current || !matchesSession(current.data, current.id, current.role)) return;
    const request = new AbortController();
    this.reads.set(current.id,request);
    this.update({exporting:true, error:""});
    try {
      const blob = await this.api.exportReport(current.id, format, request.signal);
      if (current !== this.state.current) return;
      this.download(blob, current.id, current.role, format);
      this.update({current:{...current,accessed:Date.now()}, exporting:false});
    } catch (e) {
      if (current !== this.state.current) return;
      if (e instanceof ApiError && (e.code === "SESSION_EXPIRED" || e.code === "SESSION_NOT_FOUND")) return this.end(reason(e));
      this.update({error:reason(e), exporting:false});
    } finally {
      if (this.reads.get(current.id) === request) this.reads.delete(current.id);
    }
  }

  async end(error = "") {
    this.recovery = undefined;
    const ids = new Set(this.cleanupIds);
    if (this.state.current) ids.add(this.state.current.id);
    if (this.state.pending?.id) ids.add(this.state.pending.id);
    this.detachUpload();
    this.update({...initialState, error});
    await Promise.all([...ids].map(id => this.remove(id)));
  }
}
