import { type ReactNode, useEffect, useRef, useState } from "react";
import type { Role } from "../api/types";
import { messageFor } from "../lib/messages";
import { Icon, Notices, roles } from "./Common";

interface Props {
  notice?: ReactNode;
  selection?: {role: Role; file: File} | null;
  onSelectRole: (role: Role) => void;
  onDiscard?: () => void;
  onStart: (role: Role, file: File, analysisDate?: string) => void;
}

export default function Upload({notice,onStart,selection,onSelectRole,onDiscard}: Props) {
  // Do not keep a second copy of a failed upload after the flow expires it.
  const [pickedRole, setRole] = useState<Role | null>(null);
  const [pickedFile, setFile] = useState<File | null>(null);
  const [analysisDate, setAnalysisDate] = useState("");
  const role = selection?.role ?? pickedRole;
  const file = selection?.file ?? pickedFile;
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const selectButton = useRef<HTMLButtonElement>(null);
  const first = useRef<HTMLInputElement>(null);
  const removeButton = useRef<HTMLButtonElement>(null);
  const restorePicker = useRef(false);
  useEffect(() => {
    if (file && restorePicker.current) {
      restorePicker.current = false;
      removeButton.current?.focus();
    } else if (!file && restorePicker.current) {
      restorePicker.current = false;
      selectButton.current?.focus();
    }
  }, [file]);

  function pick(files: FileList | null) {
    if (!files?.length) return;
    const f = files[0];
    const problem = files.length > 1 ? "Chỉ chọn một tệp mỗi lần."
      : !/\.(pdf|docx)$/i.test(f.name) ? messageFor("UNSUPPORTED_FILE_TYPE")
      : f.size > 10 * 1024 * 1024 ? messageFor("FILE_TOO_LARGE")
      : !f.size ? "Tệp rỗng. Hãy chọn tệp có nội dung." : "";
    if (!problem) {
      restorePicker.current = document.activeElement === selectButton.current;
      setRole(role);
      onDiscard?.();
      setFile(f);
    }
    setError(problem);
  }

  return <main className="landing">
    <section className="hero">
      <div><small>NHÓM 6 / KIỂM TRA HỢP ĐỒNG</small>
      <h1 tabIndex={-1}>Đọc rõ hợp đồng.<br/><em>Biết điều cần hỏi.</em></h1>
      <p>Đọc từng điều khoản cùng lời giải thích và căn cứ pháp lý theo vai trò của bạn.</p>
      <button onClick={() => {
        first.current?.focus({preventScroll:true});
        first.current?.closest("form")?.scrollIntoView({behavior:"smooth", block:"center"});
      }}>Bắt đầu kiểm tra <span aria-hidden="true">↓</span></button>
      </div>
      <img className="court" src="/court.svg" alt="" width="700" height="520"/>
    </section>
    <div className="upload-stage">
    <form className="card upload" onSubmit={e => {e.preventDefault(); if(role && file && !error) onStart(role, file, analysisDate || undefined);}}>
      <div className="heading"><h2>Kiểm tra hợp đồng</h2>
        <button type="button" className="link" onClick={() => {
          document.querySelector<HTMLElement>(".hero h1")?.focus({preventScroll:true});
          window.scrollTo({top:0, behavior:"smooth"});
        }}>Về đầu trang ↑</button>
      </div>
      <fieldset>
        <legend>Chọn vai trò của bạn trong hợp đồng</legend>
        {(["EMPLOYEE","EMPLOYER"] as const).map(value => <label className="choice" key={value}>
          <input ref={value === "EMPLOYEE" ? first : undefined} type="radio" name="role" checked={role===value}
            value={value} onChange={() => selection ? onSelectRole(value) : setRole(value)}/>
          <Icon name={value==="EMPLOYEE" ? "person" : "office"}/><span><b>{roles[value]}</b><small>{value==="EMPLOYEE"
            ? "Xem quyền lợi trước khi ký."
            : "Rà soát trước khi gửi hợp đồng."}</small></span>
        </label>)}
      </fieldset>
      <div className={dragging ? "drop dragging" : "drop"} role="group" aria-label="Hợp đồng lao động"
        onDragOver={e => {e.preventDefault(); setDragging(true);}}
        onDragLeave={() => setDragging(false)}
        onDrop={e => {e.preventDefault(); setDragging(false); pick(e.dataTransfer.files);}}>
        <input type="file" hidden ref={picker} accept=".pdf,.docx" onChange={e => {
          pick(e.target.files); e.target.value="";
        }}/>
        {file ? <><Icon name="file"/><span>{file.name}<small>{(file.size/1024).toLocaleString("vi-VN",{maximumFractionDigits:2})} KB</small></span>
          <button ref={removeButton} type="button" className="link" onClick={() => {setRole(role);onDiscard?.();restorePicker.current = true; setFile(null);setError("");}}>Bỏ tệp</button></>
          : <><button ref={selectButton} type="button" className="link" onClick={() => picker.current?.click()}><Icon name="upload"/>Chọn tệp</button> hoặc kéo thả vào đây</>}
      </div>
      <small className="file-hint">PDF có chữ (≤ 30 trang) hoặc DOCX (≤ 100.000 ký tự) · tối đa 10 MB · không hỗ trợ bản quét.</small>
      <details className="date-override">
        <summary>
          <span>Mốc pháp lý đối chiếu</span>
          <b>{analysisDate ? analysisDate.split("-").reverse().join("/") : "Tự động theo hợp đồng"}</b>
        </summary>
        <div className="date-override-body">
          <label>
            <span>Chọn mốc ngày khác</span>
            <input type="date" min="2018-01-01" max="2027-02-28" value={analysisDate}
              onChange={e => setAnalysisDate(e.target.value)}/>
          </label>
          {analysisDate && <button type="button" className="link" onClick={() => setAnalysisDate("")}>Dùng tự động</button>}
          <small>Mặc định tự áp dụng đúng luật tại thời điểm ký hợp đồng. Chọn ngày hôm nay để đối chiếu luật hiện hành.</small>
        </div>
      </details>
      {error && <div role="alert">{error}
        {file && <> Tệp trước vẫn được giữ. <button type="button" className="link" onClick={() => setError("")}>Dùng tệp trước</button></>}
      </div>}
      {notice}
      <button type="submit" disabled={!role || !file || !!error}>Phân tích hợp đồng</button>
      <Notices compact/>
    </form>
    </div>
  </main>;
}
