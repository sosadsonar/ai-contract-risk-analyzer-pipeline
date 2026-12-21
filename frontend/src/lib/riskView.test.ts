import { describe, expect, it } from "vitest";
import type { FinalResult, RiskResult } from "../api/types";
import fixture from "../../../backend/app/session/fixtures/mock_final_result_v1.json";
import { clauseDisplayMap } from "./display";
import { buildRiskView, matchingClause, matchesSession } from "./riskView";

const data = fixture as FinalResult;
const make = (id: string): RiskResult => ({...data.risks[0], clause_id:id, severity:null,
  evidence_status:"INSUFFICIENT_EVIDENCE", citation_ids:[]});

describe("buildRiskView", () => {
  it("assigns one exclusive bucket per clause, prioritises review and preserves input", () => {
    const risks: RiskResult[] = [make("cl_0002"), {...make("cl_0001"), needs_review:true}];
    const result = {...data, risks};
    const view = buildRiskView(result, "ALL", "deleted");
    expect(view.counts).toEqual({ALL:2,HIGH:0,MEDIUM:0,LOW:0,REVIEW:1,INSUFFICIENT:1});
    expect(view.activeId).toBe("cl_0001");
    expect(risks[0].clause_id).toBe("cl_0002");
    expect(buildRiskView(result,"REVIEW","cl_0002").items).toEqual([risks[1]]);
    expect(buildRiskView(result,"LOW",null)).toMatchObject({items:[],activeId:null});
  });

  it("counts a multi-label clause once, ignoring related references", () => {
    const risks = [{...data.risks[0], risk_labels:["BONUS_BENEFITS","PROBATION"], related_clause_ids:["cl_0002"]}];
    expect(buildRiskView({...data, risks},"ALL",null).counts.HIGH).toBe(1);
  });

  it("keeps repeated printed numbers separate and reads combining marks", () => {
    const labels = clauseDisplayMap(["7.5. 😀", "Khoản 4.4: lương", "7.5 Tên"].map((original_text,i) =>
      ({...data.clauses[0], original_text, clause_id:String(i), start_char:i})));
    expect([...labels.values()]).toEqual(["Khoản 7.5","Khoản 4.4","Khoản 7.5"]);
  });

  it("matches source, never printed number or ID alone", () => {
    const old = data.clauses[0];
    expect(matchingClause(data,{...old, clause_id:"changed"})).toBe(old.clause_id);
    expect(matchingClause(data,data.clauses[1])).toBeNull();
    expect(matchingClause(data,{...old, start_char:1})).toBeNull();
  });

  it("rejects corrupt source spans and missing legal references", () => {
    const valid = (result:FinalResult) => matchesSession(result, data.session_id, data.role);
    expect(valid(data)).toBe(true);
    expect(valid({...data,canonical_text:"😀"+data.canonical_text})).toBe(false);
    expect(valid({...data,citations:[]})).toBe(false);
    expect(valid({...data,citations:[{...data.citations[0],content:""}]})).toBe(false);
    expect(valid({...data,risks:[{...data.risks[0],risk_basis:[]}]})).toBe(false);
    expect(valid({...data,risks:[{...data.risks[0],risk_labels:["PROBATION"]}]})).toBe(false);
    expect(valid({...data,risks:[{...data.risks[0],related_clause_ids:["stale"]}]})).toBe(false);
  });
});

it("rejects stale or inconsistent evidence before enabling Word export", () => {
  const risk=data.risks[0];
  const valid=(r:RiskResult)=>matchesSession({...data,risks:[r]},data.session_id,data.role);
  expect(valid({...risk,related_clause_ids:[risk.clause_id]})).toBe(false);
  expect(valid({...risk,related_clause_ids:["cl_0002","cl_0002"]})).toBe(false);
  expect(valid({...risk,citation_ids:[...risk.citation_ids,...risk.citation_ids]})).toBe(false);
  expect(valid({...risk,risk_labels:[...risk.risk_labels,...risk.risk_labels],risk_basis:[...risk.risk_basis,...risk.risk_basis]})).toBe(false);
  expect(valid({...make(risk.clause_id),needs_review:true})).toBe(true);
});

it("keeps suggestions in the opt-in view and rejects ungrounded drafts", () => {
  const recommendation = { action:"Đối chiếu", suggested_text:"Câu sửa thử nghiệm." };
  const risk = {...data.risks[0], recommendation};
  const valid = (r:RiskResult) => matchesSession({...data,schema_version:"final_result_v2",risks:[r]},data.session_id,data.role);
  expect(valid(risk)).toBe(true);
  expect(matchesSession({...data,risks:[risk]},data.session_id,data.role)).toBe(false);
  expect(valid({...make(risk.clause_id),recommendation})).toBe(false);
  expect(valid({...risk,recommendation:{...recommendation,suggested_text:"  "}})).toBe(false);
});

it("accepts sourced clarifications and exception pairs only in the draft view", () => {
  const check=(label:string, keys:string[], basis:"AMBIGUOUS"|"LEGAL_VIOLATION",links:string[]=[])=>{
    const r: RiskResult={...data.risks[0],risk_labels:[label],risk_basis:[{label,basis_type:basis}],
      recommendation:{action:"Xác nhận",suggested_text:"Câu sửa"},citation_ids:keys,related_clause_ids:links};
    return matchesSession({...data,schema_version:"final_result_v2",risks:[r],
      citations:keys.map(citation_id=>({...data.citations[0],citation_id}))},data.session_id,data.role);
  };
  const pair=["BLLD2019:art107:cl2:pta","BLLD2019:art108"];
  expect(check("WORKING_HOURS_OVERTIME",pair,"LEGAL_VIOLATION")).toBe(true);
  expect(check("WORKING_HOURS_OVERTIME",[pair[0],"other"],"LEGAL_VIOLATION")).toBe(false);
  expect(check("REST_AND_LEAVE",["BLLD2019:art113:cl4"],"AMBIGUOUS")).toBe(true);
  expect(check("BONUS_BENEFITS",["BLLD2019:art104:cl1"],"AMBIGUOUS")).toBe(true);
  expect(check("PAYMENT_TIMING_METHOD",["BLLD2019:art97:cl2"],"AMBIGUOUS",["cl_0002"])).toBe(true);
  expect(check("PAYMENT_TIMING_METHOD",["BLLD2019:art97:cl2"],"AMBIGUOUS")).toBe(false);
  expect(check("REST_AND_LEAVE",["BLLD2019:art113:cl4"],"AMBIGUOUS",["cl_0002"])).toBe(false);
});

it("limits probation negotiation to a supported employee disadvantage", () => {
  const r:RiskResult={...data.risks[0],risk_labels:["PROBATION"],risk_basis:[{label:"PROBATION",basis_type:"UNFAVORABLE"}],
    recommendation:{action:"Thương lượng",suggested_text:"Hưởng đủ lương."},severity:"LOW",citation_ids:["BLLD2019:art26"]};
  const check=(role:FinalResult["role"])=>matchesSession({...data,role,schema_version:"final_result_v2",risks:[r],
    citations:[{...data.citations[0],citation_id:"BLLD2019:art26",article:"26"}]},data.session_id,role);
  expect(check("EMPLOYEE")).toBe(true);
  expect(check("EMPLOYER")).toBe(false);
});

it.each([
  ["invalid clause labels", (d:FinalResult)=>Object.assign(d.clauses[0],{clause_labels:null})],
  ["non-text clause number", (d:FinalResult)=>Object.assign(d.citations[0],{clause:{}})],
  ["invalid basis", (d:FinalResult)=>Object.assign(d.risks[0].risk_basis[0],{basis_type:"random"})],
  ["blank label", (d:FinalResult)=>{d.risks[0].risk_labels[0]=d.risks[0].risk_basis[0].label=" "}],
  ["invalid review flag", (d:FinalResult)=>Object.assign(d.risks[0],{needs_review:0})],
] as const)("blocks malformed display fields: %s", (_,mutate) => {
  const copy=structuredClone(data);
  mutate(copy);
  expect(matchesSession(copy,data.session_id,data.role)).toBe(false);
});
