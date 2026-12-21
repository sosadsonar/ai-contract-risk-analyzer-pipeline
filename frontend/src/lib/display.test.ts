import { describe, expect, it } from "vitest";
import type { Citation, Clause } from "../api/types";
import { officialLaw, citationHeading, clauseDisplayMap, relatedLine } from "./display";

const clauses: Clause[] = [
  { clause_id: "cl_0002", original_text: "Điều 3. Tiền lương", start_char: 20, end_char: 38, clause_labels: ["OTHER"] },
  { clause_id: "cl_0001", original_text: "HỢP ĐỒNG LAO ĐỘNG", start_char: 0, end_char: 17, clause_labels: ["OTHER"] },
  { clause_id: "cl_0003", original_text: "1. Lương chính", start_char: 40, end_char: 54, clause_labels: ["OTHER"] },
];

it("opens only a matched official consolidated labour code",()=>{
  const c={citation_id:"BLLD2019:art98:cl1:pta",document_name:"Bộ luật Lao động số 45/2019/QH14",article:"98",clause:"1",content:"test"};
  expect(officialLaw(c)).toContain("docid=217002");
  for (const changed of [{article:"99"},{clause:"3"},{document_name:"Other"},{citation_id:"x:art98:cl1:pta"}])
    expect(officialLaw({...c,...changed})).toBeNull();
});
describe("display (X-23)", () => {
  const point: Citation = { citation_id: "BLLD2019:art107:cl2:pta", document_name: "Bộ luật Lao động 2019",
    article: "107", clause: "2", content: "Trích đoạn giả lập." };

  it("hiển thị điểm với tên văn bản đầy đủ", () => {
    const c = { ...point, document_name: "Bộ luật Lao động số 45/2019/QH14" };
    expect(citationHeading(c)).toBe("Điểm a Khoản 2 Điều 107 Bộ luật Lao động số 45/2019/QH14");
  });

  it.each(["a", "đ"])("hiện đúng điểm %s của nguồn đã xác định", letter => {
    const c = { ...point, citation_id: `BLLD2019:art107:cl2:pt${letter}` };
    expect(citationHeading(c)).toBe(`Điểm ${letter} Khoản 2 Điều 107 Bộ luật Lao động 2019`);
  });

  it.each([
    { citation_id: "OTHER:art107:cl2:pta" }, { document_name: "Văn bản khác" },
    { article: "108" }, { clause: "3" }, { clause: undefined },
    { citation_id: "BLLD2019:art107:cl2:ptab" }, { citation_id: "BLLD2019:art107:cl2:pta\n" },
  ])("không suy đoán điểm khi nguồn không khớp %o", change => {
    const c = { ...point, ...change };
    expect(citationHeading(c)).toBe(citationHeading({ ...c, citation_id: "X" }));
  });

  it("dùng số Điều khi clause mở đầu bằng heading, còn lại dùng thứ tự", () => {
    const m = clauseDisplayMap(clauses);
    expect(m.get("cl_0002")).toBe("Điều 3");
    expect(m.get("cl_0001")).toBe("Điều khoản số 1");
    expect(m.get("cl_0003")).toBe("Điều khoản số 3");
  });

  it("dòng Liên quan", () => {
    const m = clauseDisplayMap(clauses);
    expect(relatedLine(["cl_0002"], m)).toBe("Liên quan: Điều 3");
    expect(relatedLine(undefined, m)).toBe("");
  });

  it("tiêu đề citation có Khoản khi nút là Khoản", () => {
    const c: Citation = { citation_id: "X", document_name: "Bộ luật Lao động 2019", article: "21", content: "…", clause: "1" };
    expect(citationHeading(c)).toBe("Khoản 1 Điều 21 Bộ luật Lao động 2019");
    expect(citationHeading({ ...c, clause: undefined })).toBe("Điều 21 Bộ luật Lao động 2019");
  });
});
it.each([
  ["BHXH2024","Luật Bảo hiểm xã hội số 41/2024/QH15"],
  ["ATVSLD2015","Luật An toàn, vệ sinh lao động số 84/2015/QH13"],
  ["BLDS2015","Bộ luật Dân sự số 91/2015/QH13"],
  ["ND2832026","Nghị định số 283/2026/NĐ-CP"],
])("aligns %s point headings with the report without adding an unrelated link", (id, name) => {
  const c = {citation_id:id+":art1:cl2:ptđ", document_name:name, article:"1", clause:"2", content:"test"};
  expect(citationHeading(c)).toBe("Điểm đ Khoản 2 Điều 1 "+name);
  expect(officialLaw(c)).toBeNull();
  expect(citationHeading({...c,document_name:"Other"})).not.toContain("Điểm");
  expect(citationHeading({...c,clause:"3"})).not.toContain("Điểm");
});
