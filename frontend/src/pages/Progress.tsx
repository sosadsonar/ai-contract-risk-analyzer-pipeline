import { useEffect, useRef, useState } from "react";
import { ApiError, retry } from "../api/client";
import type { Role } from "../api/types";
import { usePolling } from "../hooks/usePolling";
import { messageFor } from "../lib/messages";
import { getStageName } from "../lib/stages";
import { mismatch } from "../lib/sessionFlow";
import { Icon, roles } from "./Common";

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

export default function Progress({sessionId,readError,role,fileName,onCompleted,onReset,onCancel,onExpired,onRetried}: Props) {
  const {status, pollError, restartPolling} = usePolling(sessionId);
  const [error, setError] = useState("");
  const [busy,setBusy] = useState(false);
  const retrying = useRef(false);
  const completed = useRef(false);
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
  const targetPercent = state === "COMPLETED" ? 100
    : progress && progress.total_units > 0
      ? Math.max(0, Math.min(100, Math.round(progress.completed_units / progress.total_units * 100))) : null;
  const [smoothPercent, setSmoothPercent] = useState<number>(targetPercent ?? 4);

  useEffect(() => {
    if (failed || rejected || expired || missing) return;
    const ceiling = state === "COMPLETED" ? 100
      : targetPercent !== null ? Math.min(96, targetPercent + 14) : 28;
    const floor = targetPercent ?? 4;
    setSmoothPercent(prev => Math.max(prev, floor));
    const id = setInterval(() => {
      setSmoothPercent(prev => {
        if (state === "COMPLETED") return Math.min(100, prev + Math.max(2, (100 - prev) * 0.35));
        if (prev < floor) return Math.min(floor, prev + Math.max(1.2, (floor - prev) * 0.28));
        if (prev < ceiling) return Math.min(ceiling, prev + 0.45);
        return prev;
      });
    }, 120);
    return () => clearInterval(id);
  }, [targetPercent, state, failed, rejected, expired, missing]);
  const percent = targetPercent;

  useEffect(() => {
    if (!wrong && state === "COMPLETED" && !completed.current) {
      completed.current = true;
      onCompleted();
    }
  }, [wrong,state,onCompleted]);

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

  return <main className="progress wrap">
    <section className="card" aria-live="polite">
    <Icon name="file"/>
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
        <h2 key={state === "COMPLETED" ? "done" : status?.stage ?? state} className="step-label" aria-current="step">{!sessionId ? "Đang tải tệp lên…" : state === "COMPLETED" ? "Đang tải kết quả…"
          : state === "VALIDATING" ? "Đang kiểm tra và tiền xử lý tài liệu…" : getStageName(status?.stage)}</h2>
        {state === "VALIDATING" && <p>{getStageName(status?.stage)}</p>}
        <progress className="sr-only" aria-label="Tiến trình phân tích" max={100} value={percent ?? undefined}/>
        <div className={percent === null ? "progress-track indeterminate" : "progress-track"} aria-hidden="true">
          <div className="progress-fill" style={{transform: `scaleX(${Math.max(0.04, Math.min(1, smoothPercent / 100))})`}}/>
        </div>
        {percent !== null && <small>{progress!.completed_units} / {progress!.total_units} đơn vị ({percent}%)</small>}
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
