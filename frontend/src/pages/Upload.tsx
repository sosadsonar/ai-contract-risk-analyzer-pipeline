import { useRef, useState } from "react";
import type { Role } from "../api/types";
import { messageFor } from "../lib/messages";
import { Icon, Notices, roles } from "./Common";

export default function Upload({onStart}: {onStart: (role: Role, file: File) => void}) {
  const [role, setRole] = useState<Role | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const first = useRef<HTMLInputElement>(null);

  function pick(files: FileList | null) {
    if (!files?.length) return;
    const f = files[0];
    const problem = files.length > 1 ? "Chỉ chọn một tệp mỗi lần."
      : !/\.(pdf|docx)$/i.test(f.name) ? messageFor("UNSUPPORTED_FILE_TYPE")
      : f.size > 10 * 1024 * 1024 ? messageFor("FILE_TOO_LARGE")
      : !f.size ? "Tệp rỗng. Hãy chọn tệp có nội dung." : "";
    setFile(problem ? null : f);
    setError(problem);
  }

  return <main className="landing">
    <section className="hero">
      <div><small>NHÓM 6 / KIỂM TRA HỢP ĐỒNG</small>
      <h1 tabIndex={-1}>Đọc rõ hợp đồng.<br/><em>Biết điều cần hỏi.</em></h1>
      <p>Đọc từng điều khoản cùng lời giải thích và căn cứ pháp lý theo vai trò của bạn.</p>
      <button onClick={() => {
        first.current?.focus({preventScroll:true});
        first.current?.closest("form")?.scrollIntoView({block:"center"});
      }}>Bắt đầu kiểm tra <span aria-hidden="true">↓</span></button>
      </div>
      <img className="court" src="/court.svg" alt="" width="700" height="520"/>
    </section>
    <div className="upload-stage">
    <form className="card upload" onSubmit={e => {e.preventDefault(); if(role && file) onStart(role,file);}}>
      <div className="heading"><h2>Kiểm tra hợp đồng</h2>
        <button type="button" className="link" onClick={() => {
          document.querySelector<HTMLElement>(".hero h1")?.focus({preventScroll:true});
          window.scrollTo(0,0);
        }}>Về đầu trang ↑</button>
      </div>
      <fieldset>
        <legend>Chọn vai trò của bạn trong hợp đồng</legend>
        {(["EMPLOYEE","EMPLOYER"] as const).map(value => <label className="choice" key={value}>
          <input ref={value === "EMPLOYEE" ? first : undefined} type="radio" name="role" checked={role===value}
            value={value} onChange={() => setRole(value)}/>
          <Icon name={value==="EMPLOYEE" ? "person" : "office"}/><span><b>{roles[value]}</b><small>{value==="EMPLOYEE"
            ? "Xem quyền lợi trước khi ký."
            : "Rà soát trước khi gửi hợp đồng."}</small></span>
        </label>)}
      </fieldset>
      <div className="drop" role="group" aria-label="Hợp đồng lao động" onDragOver={e => e.preventDefault()}
        onDrop={e => {e.preventDefault(); pick(e.dataTransfer.files);}}>
        <input type="file" hidden ref={picker} accept=".pdf,.docx" onChange={e => {
          pick(e.target.files); e.target.value="";
        }}/>
        {file ? <><Icon name="file"/><span>{file.name}<small>{(file.size/1024).toLocaleString("vi-VN",{maximumFractionDigits:2})} KB</small></span>
          <button type="button" className="link" onClick={() => {setFile(null);setError("");}}>Bỏ tệp</button></>
          : <><button type="button" className="link" onClick={() => picker.current?.click()}><Icon name="upload"/>Chọn tệp</button> hoặc kéo thả vào đây</>}
      </div>
      <small>Một tệp tối đa 10 MB. PDF có chữ tối đa 30 trang hoặc DOCX tối đa 100.000 ký tự chuẩn hóa. Không hỗ trợ bản quét.</small>
      {error && <p role="alert">{error}</p>}
      <Notices/>
      <button type="submit" disabled={!role || !file}>Phân tích hợp đồng</button>
    </form>
    </div>
  </main>;
}
