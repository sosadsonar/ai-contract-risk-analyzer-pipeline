import { Component, type ErrorInfo, type ReactNode, useEffect, useRef, useState } from "react";
import * as api from "./api/client";
import type { Role } from "./api/types";
import { initialState, SessionFlow } from "./lib/sessionFlow";
import Progress from "./pages/Progress";
import Result from "./pages/Result";
import Upload from "./pages/Upload";
import { Icon, RuntimeContext } from "./pages/Common";

function download(blob: Blob, id: string, role: Role, format: "docx" | "pdf" = "docx") {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "bao-cao-" + role.toLowerCase() + "-" + id.slice(0,8) + "." + format;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

class AppErrorBoundary extends Component<{children: ReactNode}, {error: Error | null}> {
  state: {error: Error | null} = {error: null};
  static getDerivedStateFromError(error: Error) { return {error}; }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("ACRA UI render error:", error, info.componentStack);
  }
  render() {
    if (this.state.error) {
      return <main className="progress wrap"><section className="card" role="alert">
        <h1>Giao diện gặp lỗi hiển thị</h1>
        <p>{this.state.error.message || "Không thể hiển thị kết quả phân tích."}</p>
        <div className="actions">
          <button onClick={() => window.location.reload()}>Tải lại trang</button>
        </div>
      </section></main>;
    }
    return this.props.children;
  }
}

export default function App() {
  return <AppErrorBoundary><AppInner/></AppErrorBoundary>;
}

function AppInner() {
  const [state, setState] = useState(initialState);
  const [flow] = useState(() => new SessionFlow(api, setState, download));
  const help = useRef<HTMLDialogElement>(null);
  const {current, pending, error, info} = state;
  const [runtime,setRuntime] = useState<api.RuntimeInfo | null>(null);
  useEffect(() => {
    let controller: AbortController;
    function refresh() {
      controller?.abort();
      controller = new AbortController();
      const {signal} = controller;
      void api.getRuntimeInfo(signal).catch(() => null).then(info => {
        if (!signal.aborted) setRuntime(info);
      });
      void flow.retryCleanup();
    }
    refresh();
    window.addEventListener("online",refresh);
    return () => {
      controller.abort();
      window.removeEventListener("online",refresh);
    };
  }, [flow]);

  // Fall back to a local retention cap only. Never present it as the server's TTL.
  const minutes = runtime?.ttl_minutes ?? 60;
  const firstAccess = Math.min(current?.accessed ?? Infinity, pending?.accessed ?? Infinity,
    state.selection?.accessed ?? Infinity);
  useEffect(() => {
    if (!Number.isFinite(firstAccess)) return;
    let timer: ReturnType<typeof setTimeout>;
    function check() {
      const remaining = firstAccess + minutes * 60_000 - Date.now();
      if (remaining <= 0) void flow.expire(minutes);
      else timer = setTimeout(check, Math.min(remaining, 2_147_483_647));
    }
    check();
    return () => clearTimeout(timer);
  }, [firstAccess, minutes, flow]);

  useEffect(() => {
    const retryAlert = document.querySelector<HTMLElement>("form.upload .alert");
    if (retryAlert) {
      retryAlert.focus({preventScroll:true});
      retryAlert.scrollIntoView({block:"center"});
      return;
    }
    window.scrollTo({top: 0, behavior: "smooth"});
    document.querySelector<HTMLElement>("main h1")?.focus({preventScroll:true});
  }, [pending?.id,current?.id]);

  const ending = useRef<HTMLDialogElement>(null);
  function end() { ending.current?.showModal(); }

  const alert = error && <div tabIndex={-1} className={state.selection ? "alert" : "wrap alert"} role="alert">{error}
      {state.canRetryCleanup && <button type="button" className="link" onClick={() => void flow.retryCleanup()}>Thử xóa lại</button>}
    </div>;

  return <RuntimeContext.Provider value={runtime}>
    <header className="site"><div className="wrap">
      <div className="brand"><Icon name="scale"/><div>NHÓM 6<small>PHÂN TÍCH HỢP ĐỒNG</small></div></div>
      <button className="link" onClick={() => help.current?.showModal()}><Icon name="book"/>Hướng dẫn sử dụng</button>
    </div></header>
    <dialog ref={help} aria-labelledby="guide">
      <h2 id="guide">Rà soát hợp đồng</h2>
      <ol>
        <li>Chọn vai trong hợp đồng, sau đó tải một tệp PDF có chữ hoặc DOCX.</li>
        <li>Bấm “Phân tích hợp đồng” và đợi phiên hoàn tất.</li>
        <li>Lọc theo mức, chọn số khoản để đọc nội dung và mở từng căn cứ.</li>
        <li>Đổi vai sẽ phân tích lại. Báo cáo DOCX/PDF gồm mọi thẻ của vai đang xem.</li>
      </ol>
      <form method="dialog"><button>Đóng</button></form>
    </dialog>
    {!state.selection && alert}
    {state.deleting && <div className="wrap alert" role="status">Đang xác nhận xóa dữ liệu phiên trên máy chủ…</div>}
    {info && <div className="wrap alert" role="status">{info}</div>}
    {pending
      ? <Progress key={pending.id} sessionId={pending.id} role={pending.role} fileName={pending.file.name}
          readError={state.readError} onCompleted={() => void flow.complete(pending.id)} onReset={end}
          onRetried={() => flow.retried(pending.id)} onExpired={reason => void flow.cancel(pending.id, reason)}
          onCancel={current ? reason => void flow.cancel(pending.id, reason) : undefined}/>
      : current
        ? <Result key={current.id} sessionId={current.id} data={current.data} role={current.role}
            fileName={current.file.name} initialId={current.activeId} initialFilter={current.filter} onReset={end}
            onSwitch={(id,filter) => void flow.switchRole(id,filter)}
            onReanalyzeDate={(dateStr,id,filter) => void flow.reanalyzeWithDate(dateStr,id,filter)}
            onExport={() => void flow.export("docx")}
            onExportPdf={() => void flow.export("pdf")} exporting={state.exporting}/>
        : <Upload notice={state.selection && alert} selection={state.selection}
            onSelectRole={role => flow.selectRole(role)} onDiscard={() => flow.discardSelection()} onStart={(role,file,analysisDate) => void flow.start(role,file,analysisDate)}/>}
    {(current || pending) && <dialog ref={ending} aria-labelledby="end-heading">
      <h2 id="end-heading">Kết thúc phiên phân tích?</h2>
      <p>Ứng dụng sẽ gửi yêu cầu xóa phiên trên máy chủ và trở về màn hình ban đầu. Báo cáo đã tải vẫn được giữ trên máy của bạn.</p>
      <div className="actions">
        <button className="outline" onClick={() => ending.current?.close()}>Quay lại</button>
        <button className="finish" onClick={() => { ending.current?.close(); void flow.end(); }}>Kết thúc phiên</button>
      </div>
    </dialog>}
  </RuntimeContext.Provider>;
}
