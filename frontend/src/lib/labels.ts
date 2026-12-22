// Tên hiển thị tiếng Việt cho mã nhãn backend trả về. UI không bao giờ hiện mã thô như PROBATION.
// Nguồn mã: backend/app/risk/taxonomy.py (21 nhãn, risk_taxonomy_v01) và backend/app/clause/taxonomy.py (12 nhãn).
// SỬA: comment cũ ghi "risk_taxonomy_v02" là sai — đã thống nhất risk_taxonomy_v01 từ 25/10 (B3, BACKEND_ISSUES.md).
// Tên tiếng Việt là ĐỀ XUẤT của frontend (tài liệu chưa có tên hiển thị chính thức), cần nhóm duyệt.
// Nếu backend thêm nhãn mới mà file này chưa có, labelName() trả về chính mã đó (không vỡ UI).

import riskNames from "../../../backend/app/result/risk_names.json";

export const RISK_LABEL_NAMES: Record<string, string> = riskNames;

export const CLAUSE_LABEL_NAMES: Record<string, string> = {
  JOB_INFO: "Công việc",
  CONTRACT_TERM: "Loại và thời hạn hợp đồng",
  COMPENSATION_BENEFITS: "Lương và phúc lợi",
  WORKING_TIME: "Thời giờ làm việc",
  LEAVE: "Nghỉ phép",
  INSURANCE_SAFETY: "Bảo hiểm, an toàn lao động",
  WORKING_CONDITIONS: "Điều kiện làm việc",
  TRAINING: "Đào tạo",
  EMPLOYEE_OBLIGATIONS_DISCIPLINE: "Nghĩa vụ và kỷ luật của người lao động",
  EMPLOYER_RIGHTS_OBLIGATIONS: "Quyền và nghĩa vụ của người sử dụng lao động",
  TERMINATION: "Chấm dứt hợp đồng",
  OTHER: "Khác",
};

export const BASIS_TYPE_NAMES: Record<string, string> = {
  LEGAL_VIOLATION: "Trái quy định pháp luật",
  UNFAVORABLE: "Bất lợi",
  AMBIGUOUS: "Mơ hồ",
};

export const SEVERITY_NAMES: Record<string, string> = { HIGH: "Cao", MEDIUM: "Trung bình", LOW: "Thấp" };

const ALL: Record<string, string> = { ...CLAUSE_LABEL_NAMES, ...RISK_LABEL_NAMES, ...BASIS_TYPE_NAMES, ...SEVERITY_NAMES };

/** Tên hiển thị của một mã; mã lạ thì trả lại nguyên mã. Lưu ý CONTRACT_TERM_TYPE (rủi ro) khác CONTRACT_TERM (clause). */
export function labelName(code: string): string {
  return Object.prototype.hasOwnProperty.call(ALL,code) ? ALL[code] : code;
}
