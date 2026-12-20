import { DATA_NOTICE, DISCLAIMER } from "../lib/notices";
import { USE_MOCK, type RuntimeInfo } from "../api/client";
import { createContext, useContext } from "react";

const paths = {
  person: "M17 8a5 5 0 1 1-10 0 5 5 0 1 1 10 0M3 22v-2a9 6 0 0 1 18 0v2",
  office: "M2 21h20M5 21V3h10v18m0-12h5v12M8 7h3m-3 4h3m-3 4h3",
  scale: "M12 3v16M4 6c4 0 6-2 8-2s4 2 8 2M4 6l-3 7h6zM20 6l-3 7h6zM1 13q3 5 6 0M17 13q3 5 6 0M6 19h12M1 21q6 0 11 2 5-2 11-2",
  book: "M12 5Q6 2 2 5v15q5-3 10 0 5-3 10 0V5q-5-3-10 0v15",
  file: "M5 2h9l5 5v15H5zM14 2v6h5M9 12h6M9 16h6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  upload: "M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5",
};
export function Icon({name}:{name:keyof typeof paths}) {
  return <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none"
    stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;
}

export const roles = { EMPLOYEE:"Người lao động", EMPLOYER:"Người sử dụng lao động" };
export const RuntimeContext = createContext<RuntimeInfo | null>(null);
const modeNotice = {
  sample: "Máy chủ nhận tệp và trả dữ liệu mẫu. Kết quả không phản ánh nội dung hợp đồng.",
  fake: "Máy chủ nhận tệp và dùng mô hình mô phỏng để kiểm tra luồng xử lý.",
  local: "Tệp được gửi đến máy chủ để phân tích bằng mô hình cục bộ trên máy chủ.",
  gemini: "Máy chủ nhận tệp và gửi nội dung đã che đến Gemini để phân tích.",
};

export function Notices() {
  const runtime = useContext(RuntimeContext);
  const mode = USE_MOCK
    ? "Giao diện mô phỏng trong trình duyệt. Tệp không được gửi đi hoặc phân tích."
    : runtime
      ? modeNotice[runtime.mode] + " Phiên hết hạn sau " + runtime.ttl_minutes + " phút không hoạt động."
      : "Tệp được gửi đến máy chủ. Chưa xác định được chế độ xử lý và thời hạn phiên. Nội dung đã che có thể được gửi đến nhà cung cấp AI.";
  return <aside className="notices" aria-label="Lưu ý pháp lý và dữ liệu">
    <p>{DISCLAIMER}</p>
    <p>{DATA_NOTICE}</p>
    <p role="status">{mode}</p>
  </aside>;
}
