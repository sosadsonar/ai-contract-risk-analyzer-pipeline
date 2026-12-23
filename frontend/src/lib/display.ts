// X-23: hiển thị số Điều thay cho clause_id kỹ thuật (cl_xxxx), cùng quy tắc với backend
// `app.result.report_model.clause_display`: clause mở đầu bằng "Điều N" ⇒ "Điều N"; còn lại
// nhận diện số khoản dạng N.M trước khi dùng thứ tự trong văn bản.
import type { Citation, Clause } from "../api/types";

const ARTICLE = /^\s*Điều\s+(\d+[a-zA-ZđĐ]?)/i;

export function clauseDisplayMap(clauses: Clause[]): Map<string, string> {
  const ordered = [...clauses].sort((a, b) => a.start_char - b.start_char);
  const out = new Map<string, string>();
  ordered.forEach((c, i) => {
    const text = c.original_text.normalize("NFC");
    const printed = /^\s*(?:Khoản\s+)?(\d+(?:\.\d+)+)(?=[.\s:)]|$)/i.exec(text);
    if (printed) {
      out.set(c.clause_id, "Khoản " + printed[1]);
      return;
    }
    const m = ARTICLE.exec(text);
    out.set(c.clause_id, m ? `Điều ${m[1]}` : `Điều khoản số ${i + 1}`);
  });
  return out;
}

/** "Liên quan: Điều 3, Điều 5" (FR-32); rỗng nếu không có related_clause_ids. */
export function relatedLine(ids: string[] | undefined, display: Map<string, string>): string {
  if (!ids || ids.length === 0) return "";
  return "Liên quan: " + ids.map((id) => display.get(id) ?? id).join(", ");
}

// v1 carries a point only inside the citation ID. Match all locator fields before displaying it.
const BLLD2019_TITLES = new Set(["Bộ luật Lao động số 45/2019/QH14", "Bộ luật Lao động 2019"]);
const POINT_TITLES = new Map<string, Set<string>>([
  ["BLLD2012", new Set(["Bộ luật Lao động số 10/2012/QH13", "Bộ luật Lao động 2012"])],
  ["BLLD2019", BLLD2019_TITLES],
  ["ND05_2015", new Set(["Nghị định số 05/2015/NĐ-CP"])],
  ["ND148_2018", new Set(["Nghị định số 148/2018/NĐ-CP"])],
  ["ND145_2020", new Set(["Nghị định số 145/2020/NĐ-CP"])],
  ["TT10_2020", new Set(["Thông tư số 10/2020/TT-BLĐTBXH"])],
  ["BHXH2014", new Set(["Luật Bảo hiểm xã hội số 58/2014/QH13"])],
  ["BHXH2024", new Set(["Luật Bảo hiểm xã hội số 41/2024/QH15"])],
  ["ND158_2025", new Set(["Nghị định số 158/2025/NĐ-CP"])],
  ["BHYT2008", new Set(["Luật Bảo hiểm y tế số 25/2008/QH12 (sửa đổi 2014)"])],
  ["BHYT2024", new Set(["Luật sửa đổi, bổ sung một số điều của Luật Bảo hiểm y tế số 51/2024/QH15"])],
  ["ND188_2025", new Set(["Nghị định số 188/2025/NĐ-CP"])],
  ["VL2013", new Set(["Luật Việc làm số 38/2013/QH13"])],
  ["VL2025", new Set(["Luật Việc làm số 74/2025/QH15"])],
  ["ND374_2025", new Set(["Nghị định số 374/2025/NĐ-CP"])],
  ["ATVSLD2015", new Set(["Luật An toàn, vệ sinh lao động số 84/2015/QH13"])],
  ["ND39_2016", new Set(["Nghị định số 39/2016/NĐ-CP"])],
  ["ND44_2016", new Set(["Nghị định số 44/2016/NĐ-CP"])],
  ["ND152_2020", new Set(["Nghị định số 152/2020/NĐ-CP"])],
  ["ND219_2025", new Set(["Nghị định số 219/2025/NĐ-CP"])],
  ["CD2012", new Set(["Luật Công đoàn số 12/2012/QH13"])],
  ["CD2024", new Set(["Luật Công đoàn số 50/2024/QH15"])],
  ["ND13_2023", new Set(["Nghị định số 13/2023/NĐ-CP"])],
  ["BVDLCN2025", new Set(["Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15"])],
  ["ND356_2025", new Set(["Nghị định số 356/2025/NĐ-CP"])],
  ["TTNCN2007", new Set(["Luật Thuế thu nhập cá nhân số 04/2007/QH12 (sửa đổi)"])],
  ["TTNCN2025", new Set(["Luật Thuế thu nhập cá nhân số 109/2025/QH15"])],
  ["ND253_2026", new Set(["Nghị định số 253/2026/NĐ-CP"])],
  ["BLDS2015", new Set(["Bộ luật Dân sự số 91/2015/QH13"])],
  ["BLTTDS2015", new Set(["Bộ luật Tố tụng dân sự số 92/2015/QH13"])],
  ["ND12_2022", new Set(["Nghị định số 12/2022/NĐ-CP"])],
  ["ND2832026", new Set(["Nghị định số 283/2026/NĐ-CP"])],
]);
const POINT = /^([A-Z0-9_]+):art([0-9]+):cl([0-9]+):pt([a-zđ])$/;
export function citationHeading(c: Citation): string {
  const parts: string[] = [];
  const point = POINT.exec(c.citation_id);
  if (point && POINT_TITLES.get(point[1])?.has(c.document_name) && point[2] === c.article && point[3] === c.clause) {
    parts.push(`Điểm ${point[4]}`);
  }
  if (c.clause) parts.push(`Khoản ${c.clause}`);
  if (c.article) parts.push(`Điều ${c.article}`);
  if (c.document_name) parts.push(c.document_name);
  return parts.join(" ") || c.citation_id;
}

const BLLD2019_LOCATOR = /^BLLD2019:art([0-9]+)(?::cl([0-9]+)(?::pt[a-zđ])?)?$/;

// Unknown ID formats cannot establish a link. A known ID must agree with the displayed locator.
export function conflictingLocator(c: Citation): boolean {
  const match = BLLD2019_LOCATOR.exec(c.citation_id);
  return !!match && (match[1] !== c.article || match[2] !== (c.clause ?? undefined));
}

/** This is a whole-document reference, not the source of the retrieved excerpt. */
export function officialLaw(c: Citation): string | null {
  if (!BLLD2019_LOCATOR.test(c.citation_id) || !BLLD2019_TITLES.has(c.document_name) ||
      conflictingLocator(c)) return null;
  return "https://vanban.chinhphu.vn/?classid=0&docid=217002&pageid=27160";
}
