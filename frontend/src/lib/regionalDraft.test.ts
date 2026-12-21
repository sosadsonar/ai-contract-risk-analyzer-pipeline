import { expect, it } from "vitest";
import fixture from "../../../backend/app/session/fixtures/mock_final_result_v1.json";
import type { FinalResult } from "../api/types";
import { matchesSession } from "./riskView";

function result(year: number, byLocation: boolean, clause: number): FinalResult {
  const base = fixture as FinalResult;
  const decree = year === 2026 ? "293/2025" : "399/2026";
  const citations = [...(byLocation ? ["31","32","33"] : ["31"]), "4"+clause].map(([article,c]) => ({
    article, clause:c, content:"trích đoạn", document_name:"Nghị định số "+decree+"/NĐ-CP",
    citation_id:"ND"+decree.replace("/", "_")+":art"+article+":cl"+c,
  }));
  const label = "WAGE_AMOUNT_COMPONENTS";
  return {...base, analysis_date:year+"-01-01", schema_version:"final_result_v2", citations,
    risks:[{clause_id:base.clauses[0].clause_id, risk_labels:[label], risk_basis:[{label,basis_type:"LEGAL_VIOLATION"}],
      explanation:"Kiểm tra mức lương", evidence_status:"SUPPORTED", severity:"HIGH",
      citation_ids:citations.map(c=>c.citation_id), recommendation:{action:"Đề nghị", suggested_text:"Điều chỉnh"}}]};
}

const accepts = (d: FinalResult) => matchesSession(d, d.session_id, d.role);
for (const year of [2026,2027]) for (const area of [true,false]) for (const unit of [1,2]) {
  it("accepts complete wage evidence "+[year,area,unit], () => expect(accepts(result(year,area,unit))).toBe(true));
}
it("rejects missing, inconsistent or unrelated wage evidence", () => {
  for (const mutate of [
    (d:FinalResult)=>{ d.risks[0].citation_ids.length=1; },
    (d:FinalResult)=>{ d.analysis_date="2027-01-01"; },
    (d:FinalResult)=>{ d.citations[0].article="2"; },
    (d:FinalResult)=>{ d.citations[2].document_name="khác"; },
    (d:FinalResult)=>{ d.risks[0].citation_ids[0]=d.citations[0].citation_id="ND399_2026:art3:cl1"; },
    (d:FinalResult)=>{ d.risks[0].citation_ids[1]=d.risks[0].citation_ids[2]; },
    (d:FinalResult)=>{ d.risks[0].severity="LOW"; },
  ]) {
    const d=result(2026,true,1);
    mutate(d);
    expect(accepts(d)).toBe(false);
  }
  expect(accepts(result(2026,true,3))).toBe(false);
});
