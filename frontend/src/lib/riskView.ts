import type { Clause, FinalResult, RiskResult, Role } from "../api/types";
import { buildCodePointIndex, cpLength, cpSlice } from "./offset";

export const FILTERS = {
  ALL: "Tất cả", HIGH: "Cao", MEDIUM: "Trung bình", LOW: "Thấp",
  INSUFFICIENT: "Chưa đủ căn cứ", REVIEW: "Cần xem xét",
};
export type RiskFilter = keyof typeof FILTERS;

export function group(risk: RiskResult) {
  if (risk.needs_review) return "REVIEW";
  if (risk.evidence_status !== "SUPPORTED" || !risk.severity) return "INSUFFICIENT";
  return risk.severity;
}

export function buildRiskView(result: FinalResult, filter: RiskFilter, activeId: string | null) {
  const counts = { ALL: 0, HIGH: 0, MEDIUM: 0, LOW: 0, REVIEW: 0, INSUFFICIENT: 0 };
  const byId = new Map(result.risks.map(r => [r.clause_id, r]));
  const items: RiskResult[] = [];
  for (const clause of [...result.clauses].sort((a,b) => a.start_char - b.start_char)) {
    const risk = byId.get(clause.clause_id);
    if (!risk) continue;
    const key = group(risk);
    counts.ALL++;
    counts[key]++;
    if (filter === "ALL" || filter === key) items.push(risk);
  }
  const selected = items.find(r => r.clause_id === activeId) ?? items[0];
  return { counts, items, activeId: selected?.clause_id ?? null };
}

export function matchingClause(data: FinalResult, old?: Clause): string | null {
  if (!old) return null;
  const match = data.clauses.find(c => c.start_char === old.start_char &&
    c.end_char === old.end_char && c.original_text === old.original_text);
  return match && data.risks.some(r => r.clause_id === match.clause_id) ? match.clause_id : null;
}

const CORPUS_CID_RE = /^[A-Z0-9_]+:art\d+(?::cl\d+)?(?::pt[a-zđ])?$/;

// Reject mismatched results before replacing a valid session or enabling export.
// The API remains responsible for taxonomy, legal validity and full schema validation.
function validDraftEvidence(r: RiskResult, linkCount: number, data: FinalResult) {
  const { role } = data;
  if (r.evidence_status !== "SUPPORTED" || r.needs_review || r.risk_labels.length !== 1) return false;
  if (!["HIGH", "MEDIUM", "LOW"].includes(r.severity ?? "")) return false;
  const label = r.risk_labels[0];
  const basis = r.risk_basis[0]?.basis_type;
  const refs = r.citation_ids;
  if (!refs.length) return false;
  if (basis === "AMBIGUOUS") {
    if (refs.length === 1 && refs[0] === "BLLD2019:art97:cl2" && label === "PAYMENT_TIMING_METHOD") {
      return linkCount === 1;
    }
    if (refs.length === 1 && refs[0] === "BLLD2019:art113:cl4" && label === "REST_AND_LEAVE") {
      return linkCount === 0;
    }
    return linkCount === 0 && refs.every(ref => CORPUS_CID_RE.test(ref));
  }
  if (basis === "UNFAVORABLE") {
    if (label === "PROBATION") {
      return role === "EMPLOYEE" && r.severity === "LOW" && !linkCount &&
        refs.length === 1 && refs[0] === "BLLD2019:art26";
    }
    return !linkCount && refs.every(ref => CORPUS_CID_RE.test(ref));
  }
  if (basis !== "LEGAL_VIOLATION" || linkCount) return false;
  if (label === "WAGE_AMOUNT_COMPONENTS" && refs.some(id => /^ND(293_2025|399_2026):/.test(id))) {
    const year = data.analysis_date.slice(0,4);
    const decree = year === "2026" ? "293/2025" : year === "2027" ? "399/2026" : null;
    if (!decree || r.severity !== "HIGH" || ![2,4].includes(refs.length)) return false;
    const prefix = "ND" + decree.replace("/", "_");
    const has = (article: string, clause: string) => {
      const id = prefix + ":art" + article + ":cl" + clause;
      return refs.includes(id) && data.citations.some(c => c.citation_id === id &&
        c.document_name === "Nghị định số " + decree + "/NĐ-CP" && c.article === article && c.clause === clause);
    };
    return has("3","1") && (refs.length === 2 || (has("3","2") && has("3","3"))) &&
      (has("4","1") || has("4","2"));
  }
  return refs.length === 1 || refs.every(ref => CORPUS_CID_RE.test(ref));
}

function nonBlank(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export function matchesSession(data: FinalResult, id: string, role: Role): boolean {
  if (data?.session_id !== id || data.role !== role || data.status !== "COMPLETED" ||
      !["final_result_v1","final_result_v2"].includes(data.schema_version) || data.offset_unit !== "unicode_code_point") return false;
  try {
    const text = data.canonical_text;
    if (!Array.isArray(data.clauses) || !Array.isArray(data.risks) || !Array.isArray(data.citations) || !text || text.normalize("NFC") !== text) return false;
    const idx = buildCodePointIndex(text);
    const ids = new Set<string>();
    let position = 0;
    for (const c of data.clauses) {
      if (!nonBlank(c.clause_id) || !Array.isArray(c.clause_labels) || !c.clause_labels.every(nonBlank) ||
          ids.has(c.clause_id) || !c.original_text || c.start_char !== position ||
          cpSlice(text, position, c.end_char, idx) !== c.original_text) return false;
      ids.add(c.clause_id);
      position = c.end_char;
    }
    if (data.citations.some(c => !nonBlank(c.citation_id) || !nonBlank(c.document_name) ||
        !nonBlank(c.article) || !nonBlank(c.content) || (c.clause != null && !nonBlank(c.clause)))) {
      return false;
    }
    const sources = new Set(data.citations.map(c => c.citation_id));
    if (position !== cpLength(idx) || sources.size !== data.citations.length ||
        new Set(data.risks.map(r => r.clause_id)).size !== data.risks.length) return false;
    return data.risks.every(r => {
      const links = r.related_clause_ids ?? [];
      if (!Array.isArray(links) || !Array.isArray(r.citation_ids) || !Array.isArray(r.risk_labels) ||
          !Array.isArray(r.risk_basis) || !r.risk_labels.every(nonBlank) || r.risk_labels.length > 3 ||
          (r.needs_review !== undefined && r.needs_review !== true) ||
          !r.risk_basis.every(b => ["AMBIGUOUS","LEGAL_VIOLATION","UNFAVORABLE"].includes(b.basis_type))) return false;
      const draft = r.recommendation;
      if (draft !== undefined && (data.schema_version !== "final_result_v2" ||
          !validDraftEvidence(r, links.length, data) ||
          !draft.action.trim() || !draft.suggested_text.trim())) return false;
      if (!ids.has(r.clause_id) || links.some(ref => ref === r.clause_id || !ids.has(ref)) ||
          new Set(links).size !== links.length || new Set(r.citation_ids).size !== r.citation_ids.length ||
          new Set(r.risk_labels).size !== r.risk_labels.length || new Set(r.risk_basis.map(b => b.basis_type)).size !== 1 ||
          !r.risk_labels.length || r.risk_labels.length !== r.risk_basis.length ||
          !r.risk_labels.every((label,i) => r.risk_basis[i].label === label && r.risk_basis[i].basis_type) || !r.explanation.trim()) return false;
      if (r.evidence_status === "INSUFFICIENT_EVIDENCE") return !r.citation_ids.length && r.severity === null;
      return r.evidence_status === "SUPPORTED" && !r.needs_review &&
        ["HIGH","MEDIUM","LOW"].includes(r.severity ?? "") && r.citation_ids.length > 0 &&
        r.citation_ids.every(ref => sources.has(ref));
    });
  } catch {
    return false;
  }
}
