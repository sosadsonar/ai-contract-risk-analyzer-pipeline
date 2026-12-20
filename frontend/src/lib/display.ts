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
const BLLD2019_POINT = /^BLLD2019:art([0-9]+):cl([0-9]+):pt([a-zđ])$/;

export function citationHeading(c: Citation): string {
  const parts: string[] = [];
  const point = BLLD2019_POINT.exec(c.citation_id);
  if (point && BLLD2019_TITLES.has(c.document_name) && point[1] === c.article && point[2] === c.clause) {
    parts.push(`Điểm ${point[3]}`);
  }
  if (c.clause) parts.push(`Khoản ${c.clause}`);
  if (c.article) parts.push(`Điều ${c.article}`);
  if (c.document_name) parts.push(c.document_name);
  return parts.join(" ") || c.citation_id;
}

/** This is a whole-document reference, not the source of the retrieved excerpt. */
export function officialLaw(c: Citation): string | null {
  const match = /^BLLD2019:art([0-9]+)(?::cl([0-9]+)(?::pt[a-zđ])?)?$/.exec(c.citation_id);
  if (!match || !BLLD2019_TITLES.has(c.document_name) ||
      match[1] !== c.article || match[2] !== (c.clause ?? undefined)) return null;
  return "https://vanban.chinhphu.vn/?classid=0&docid=217002&pageid=27160";
}
