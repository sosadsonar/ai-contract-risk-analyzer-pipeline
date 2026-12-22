import { useEffect, useRef, useState } from "react";
import { ApiError, retry } from "../api/client";
import type { Role } from "../api/types";
import { usePolling } from "../hooks/usePolling";
import { messageFor } from "../lib/messages";
import { getStageName } from "../lib/stages";
import { mismatch } from "../lib/sessionFlow";
import { roles } from "./Common";

interface Props {
  sessionId: string;
  readError?: string;
  fileName?: string;
  role: Role;
  onCompleted: () => void;
  onReset: () => void;
  onCancel?: (reason: string) => void;
  onExpired?: (reason: string) => void;
  onRetried?: () => void;
}

const STAGE_RANGE: Record<string, [number, number]> = {
  UPLOAD: [6, 14],
  EXTRACTION: [12, 20],
  SCOPE_PRECHECK: [18, 26],
  PII_MASKING: [24, 33],
  SEGMENTATION: [33, 43],
  CLAUSE_GRAPH: [42, 50],
  CLAUSE_CLASSIFICATION: [50, 66],
  LEGAL_RETRIEVAL: [66, 78],
  RISK_ANALYSIS: [78, 92],
  CITATION_VALIDATION: [92, 96],
  ASSEMBLY: [96, 98],
  EXPORT: [97, 99],
};

export default function Progress({sessionId,readError,role,fileName,onCompleted,onReset,onCancel,onExpired,onRetried}: Props) {
  const {status, pollError, restartPolling} = usePolling(sessionId);
  const [error, setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const retrying = useRef(false);
  const completed = useRef(false);
  const onCompletedRef = useRef(onCompleted);
  onCompletedRef.current = onCompleted;
  const wrong = status && status.session_id !== sessionId;
  const state = status?.status;
  const expired = state === "EXPIRED" || pollError === "SESSION_EXPIRED";
  const missing = pollError === "SESSION_NOT_FOUND";
  const failed = state === "FAILED";
  const rejected = state === "REJECTED";
  const problem = wrong ? mismatch : expired ? messageFor("SESSION_EXPIRED")
    : missing ? messageFor(pollError) : failed || rejected ? messageFor(status?.error_code) : "";
  const count = status?.manual_retry_count ?? 0;
  const progress = status?.progress;
  const percent = progress && progress.total_units > 0
    ? Math.max(0, Math.min(100, Math.round(progress.completed_units / progress.total_units * 100))) : null;
  const stageBounds: [number, number] = state === "COMPLETED"
    ? [100, 100]
    : (status?.stage && STAGE_RANGE[status.stage]) || (state === "VALIDATING" ? [10, 22] : [4, 15]);
  const floor = state === "COMPLETED" ? 100
    : percent !== null ? Math.max(stageBounds[0], percent) : stageBounds[0];
  const ceiling = state === "COMPLETED" ? 100
    : percent !== null ? Math.min(97, Math.max(stageBounds[1], percent + 10)) : stageBounds[1];
  const [smoothPercent, setSmoothPercent] = useState<number>(state === "COMPLETED" ? 100 : (percent ?? 4));

  useEffect(() => {
    if (failed || rejected || expired || missing) return;
    if (state === "COMPLETED") {
      setSmoothPercent(100);
      return;
    }
    const id = setInterval(() => {
      setSmoothPercent(prev => {
        if (prev < floor) return Math.min(floor, prev + Math.max(1.2, (floor - prev) * 0.24));
        if (prev < ceiling) return Math.min(ceiling, prev + Math.max(0.18, (ceiling - prev) * 0.055));
        return prev;
      });
    }, 85);
    return () => clearInterval(id);
  }, [floor, ceiling, state, failed, rejected, expired, missing]);

  useEffect(() => {
    if (readError) setFinishing(false);
  }, [readError]);

  useEffect(() => {
    if (!wrong && state === "COMPLETED" && !completed.current) {
      completed.current = true;
      setSmoothPercent(100);
      const fadeTimer = setTimeout(() => setFinishing(true), 320);
      const doneTimer = setTimeout(() => onCompletedRef.current(), 620);
      return () => {
        clearTimeout(fadeTimer);
        clearTimeout(doneTimer);
      };
    }
  }, [wrong, state]);

  useEffect(() => {
    if (!wrong && (expired || missing)) onExpired?.(problem);
  }, [wrong, expired, missing, problem, onExpired]);

  async function retryFailed() {
    if (retrying.current || busy || wrong || !failed || count >= 2) return;
    retrying.current = true;
    setBusy(true);
    setError("");
    try {
      const next = await retry(sessionId);
      if (next.session_id === sessionId) {
        onRetried?.();
        restartPolling(next);
      } else setError(mismatch);
    } catch (e) {
      const message = messageFor(e instanceof ApiError ? e.code : null);
      if (e instanceof ApiError && (e.code === "SESSION_EXPIRED" || e.code === "SESSION_NOT_FOUND")) {
        onExpired?.(message);
      } else {
        setError(message);
        // The server may already have accepted the POST. Re-read before offering another attempt.
        restartPolling(undefined, e instanceof ApiError ? e.retryAfterMs : 0);
      }
    } finally {
      retrying.current = false;
      setBusy(false);
    }
  }

  const scanning = !readError && !problem && state !== "COMPLETED";

  return <main className={finishing ? "progress wrap finishing" : "progress wrap"}>
    <section className="card" aria-live="polite">
    <div className={scanning ? "scan-visual scanning" : "scan-visual"} aria-hidden="true">
      <svg viewBox="0 0 128 116" width="128" height="116" fill="none">
        <rect x="24" y="10" width="70" height="92" rx="5" fill="#fbfaf7" stroke="#c8d0cc" strokeWidth="1.4"/>
        <path d="M74 10v16h20" stroke="#c8d0cc" strokeWidth="1.4" strokeLinejoin="round"/>
        <line x1="36" y1="24" x2="64" y2="24" stroke="#96550e" strokeWidth="2.2" strokeLinecap="round" opacity="0.7"/>
        <line x1="36" y1="36" x2="82" y2="36" stroke="#c7cfcb" strokeWidth="2" strokeLinecap="round"/>
        <line x1="36" y1="45" x2="76" y2="45" stroke="#d5dcd8" strokeWidth="2" strokeLinecap="round"/>
        <line x1="36" y1="54" x2="82" y2="54" stroke="#c7cfcb" strokeWidth="2" strokeLinecap="round"/>
        <line x1="36" y1="63" x2="70" y2="63" stroke="#d5dcd8" strokeWidth="2" strokeLinecap="round"/>
        <line x1="36" y1="72" x2="80" y2="72" stroke="#c7cfcb" strokeWidth="2" strokeLinecap="round"/>
        <line x1="36" y1="81" x2="62" y2="81" stroke="#d5dcd8" strokeWidth="2" strokeLinecap="round"/>
        <line x1="64" y1="92" x2="82" y2="92" stroke="#96550e" strokeWidth="1.4" strokeLinecap="round" opacity="0.55"/>
        <g className="scan-loupe">
          <circle cx="58" cy="54" r="16" fill="#96550e" fillOpacity="0.09" stroke="#19343e" strokeWidth="2"/>
          <circle cx="58" cy="54" r="12.5" stroke="#96550e" strokeWidth="0.9" strokeOpacity="0.45"/>
          <path d="M51 47a9 9 0 0 1 9-2" stroke="#ffffff" strokeWidth="1.6" strokeLinecap="round" opacity="0.85"/>
          <line x1="69.5" y1="65.5" x2="82" y2="78" stroke="#19343e" strokeWidth="3.2" strokeLinecap="round"/>
          <line x1="72" y1="68" x2="80.5" y2="76.5" stroke="#96550e" strokeWidth="1.4" strokeLinecap="round"/>
        </g>
      </svg>
    </div>
    <h1 tabIndex={-1}>{onCancel ? "Đang đổi vai" : "Đang phân tích hợp đồng"}</h1>
    <p>{fileName} · <strong>{roles[role]}</strong></p>
      {readError ? <div role="alert">
        <h2>Chưa tải được kết quả</h2>
        <p>{readError} Tải lại để tiếp tục phiên này.</p>
      </div> : problem ? <div role="alert">
        <h2>{wrong ? "Không thể đọc trạng thái" : expired ? "Phiên làm việc đã hết hạn"
          : missing ? "Không tìm thấy phiên làm việc" : rejected ? "Tài liệu không hợp lệ"
          : "Quá trình phân tích bị gián đoạn"}</h2>
        <p>{problem}</p>
        {rejected && <p>Hãy mở phiên mới và chọn hợp đồng lao động có văn bản đọc được.</p>}
        {failed && <p>Số lần đã thử lại {count} / 2</p>}
      </div> : <>
        <h2 key={state === "COMPLETED" ? "done" : status?.stage ?? state} className="step-label" aria-current="step">{!sessionId ? "Đang tải tệp lên…" : state === "COMPLETED" ? "Hoàn tất — Đang tải kết quả…"
          : state === "VALIDATING" ? "Đang kiểm tra và tiền xử lý tài liệu…" : getStageName(status?.stage)}</h2>
        {state === "VALIDATING" && <p>{getStageName(status?.stage)}</p>}
        <progress className="sr-only" aria-label="Tiến trình phân tích" max={100} value={percent ?? undefined}/>
        <div className={percent === null ? "progress-track indeterminate" : "progress-track"} aria-hidden="true">
          <div className="progress-fill" style={{transform: `scaleX(${Math.max(0.04, Math.min(1, smoothPercent / 100))})`}}/>
        </div>
        {progress && percent !== null && <small>{progress.completed_units} / {progress.total_units} đơn vị ({percent}%)</small>}
        {pollError && <p role="alert">{messageFor(pollError)}</p>}
      </>}
      {error && (!status || failed) && <p role="alert">{error}</p>}
      <div className="actions">
        {readError && <button onClick={onCompleted}>Tải lại kết quả</button>}
        {failed && !wrong && count < 2 && <button disabled={busy} onClick={retryFailed}>Thử lại</button>}
        {onCancel && <button className="outline" onClick={() => onCancel(problem)}>Quay lại vai cũ</button>}
        <button className="outline" onClick={onReset}>
          {problem && !onCancel ? "Mở phiên mới" : "Hủy và kết thúc phiên"}
        </button>
      </div>
    </section>
  </main>;
}
