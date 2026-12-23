import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Citation, Clause, FinalResult, RiskResult, StatusResponse } from "../api/types";
import { citationHeading, clauseDisplayMap, relatedLine } from "../lib/display";
import { messageFor } from "../lib/messages";
import { DATA_NOTICE, DISCLAIMER } from "../lib/notices";
import { buildSegments } from "../lib/segments";
import Upload from "./Upload";
import Result from "./Result";
import { Notices, RuntimeContext } from "./Common";
import fixture from "../../../backend/app/session/fixtures/mock_final_result_v1.json";

let mockPollState: {
  status: StatusResponse | null;
  pollError: string | null;
  restartPolling: (s: StatusResponse) => void;
} = {
  status: null,
  pollError: null,
  restartPolling: () => {},
};

vi.mock("../hooks/usePolling", () => ({
  usePolling: () => mockPollState,
}));

import Progress from "./Progress";

describe("Upload page SSR contract", () => {
  it("renders mandatory role choices, file limit, and BRD Appendix A notices", () => {
    const html = renderToStaticMarkup(createElement(Upload, { onStart: () => {}, onSelectRole: () => {} }));
    expect(html).toContain('value="EMPLOYEE"');
    expect(html).toContain('value="EMPLOYER"');
    expect(html).toContain('accept=".pdf,.docx"');
    expect(html).toContain("tối đa 10 MB");
    expect(html).toContain(DISCLAIMER);
    expect(html).toContain(DATA_NOTICE);
  });
});

describe("Progress page SSR contract (VALIDATING / REJECTED / FAILED / SESSION_NOT_FOUND)", () => {
  it("renders COMPLETED with null progress without crashing", () => {
    mockPollState = {
      status: {
        session_id: "sess-done",
        status: "COMPLETED",
        stage: "ASSEMBLY",
        manual_retry_count: 0,
        progress: null,
        error_code: null,
        updated_at: "2026-12-22T08:00:00Z",
      },
      pollError: null,
      restartPolling: () => {},
    };
    const html = renderToStaticMarkup(
      createElement(Progress, {
        sessionId: "sess-done",
        role: "EMPLOYEE",
        onCompleted: () => {},
        onReset: () => {},
      }),
    );
    expect(html).toContain("Đang tải kết quả");
    expect(html).not.toContain("đơn vị");
  });

  it("renders VALIDATING stage without exposing raw internal error codes", () => {
    mockPollState = {
      status: {
        session_id: "sess-1",
        status: "VALIDATING",
        stage: "SCOPE_PRECHECK",
        manual_retry_count: 0,
        progress: { completed_units: 1, total_units: 4 },
        error_code: null,
        updated_at: "2026-12-08T12:00:00Z",
      },
      pollError: null,
      restartPolling: () => {},
    };
    const html = renderToStaticMarkup(
      createElement(Progress, {
        sessionId: "sess-1",
        role: "EMPLOYEE",
        onCompleted: () => {},
        onReset: () => {},
      }),
    );
    expect(html).toContain("Người lao động");
    expect(html).toContain("Đang kiểm tra và tiền xử lý tài liệu…");
    expect(html).toContain("25%");
    expect(html).toContain("Hủy và kết thúc phiên");
  });

  it("renders REJECTED without a Retry button (DEC-02 / TDD §5.9)", () => {
    mockPollState = {
      status: {
        session_id: "sess-rej",
        status: "REJECTED",
        stage: "SCOPE_PRECHECK",
        manual_retry_count: 0,
        progress: null,
        error_code: "NOT_LABOR_CONTRACT",
        updated_at: "2026-12-08T12:00:00Z",
      },
      pollError: null,
      restartPolling: () => {},
    };
    const html = renderToStaticMarkup(
      createElement(Progress, {
        sessionId: "sess-rej",
        role: "EMPLOYER",
        onCompleted: () => {},
        onReset: () => {},
      }),
    );
    expect(html).toContain("Tài liệu không hợp lệ");
    expect(html).toContain(messageFor("NOT_LABOR_CONTRACT"));
    expect(html).not.toContain("Thử lại");
    expect(html).toContain("Mở phiên mới");
  });

  it("renders FAILED with Retry button when manual_retry_count < 2, and hides Retry at 2", () => {
    mockPollState = {
      status: {
        session_id: "sess-fail",
        status: "FAILED",
        stage: "RISK_ANALYSIS",
        manual_retry_count: 1,
        progress: null,
        error_code: "AI_TIMEOUT",
        updated_at: "2026-12-08T12:00:00Z",
      },
      pollError: null,
      restartPolling: () => {},
    };
    const htmlCanRetry = renderToStaticMarkup(
      createElement(Progress, {
        sessionId: "sess-fail",
        role: "EMPLOYEE",
        onCompleted: () => {},
        onReset: () => {},
      }),
    );
    expect(htmlCanRetry).toContain("Thử lại");
    expect(htmlCanRetry).toContain("1 / 2");

    mockPollState = {
      ...mockPollState,
      status: { ...mockPollState.status!, manual_retry_count: 2 },
    };
    const htmlExhausted = renderToStaticMarkup(
      createElement(Progress, {
        sessionId: "sess-fail",
        role: "EMPLOYEE",
        onCompleted: () => {},
        onReset: () => {},
      }),
    );
    expect(htmlExhausted).not.toContain("Thử lại");
    expect(htmlExhausted).toContain("2 / 2");
  });

  it("renders dedicated SESSION_NOT_FOUND branch", () => {
    mockPollState = {
      status: null,
      pollError: "SESSION_NOT_FOUND",
      restartPolling: () => {},
    };
    const html = renderToStaticMarkup(
      createElement(Progress, {
        sessionId: "sess-gone",
        role: "EMPLOYEE",
        onCompleted: () => {},
        onReset: () => {},
      }),
    );
    expect(html).toContain("Không tìm thấy phiên làm việc");
    expect(html).toContain(messageFor("SESSION_NOT_FOUND"));
  });
});

describe("Result highlight & display helpers (INV-12 non-BMP + X-23)", () => {
  it("preserves exact non-BMP Unicode code-point slicing and X-23 labels", () => {
    const line1 = "Điều 1. Công việc 😀 tại chi nhánh 𠀀.";
    const line2 = "Điều 2. Công ty giữ bản chính văn bằng.";
    const canonical = `${line1}\n${line2}`;
    const cpLen1 = Array.from(line1).length;
    const cpTotal = Array.from(canonical).length;

    const clauses: Clause[] = [
      {
        clause_id: "cl_0001",
        original_text: line1,
        start_char: 0,
        end_char: cpLen1,
        clause_labels: ["JOB_INFO"],
      },
      {
        clause_id: "cl_0002",
        original_text: line2,
        start_char: cpLen1 + 1,
        end_char: cpTotal,
        clause_labels: ["EMPLOYER_RIGHTS_OBLIGATIONS"],
      },
    ];
    const risks: RiskResult[] = [
      {
        clause_id: "cl_0002",
        risk_labels: ["DEPOSIT_DOCUMENT_HELD"],
        risk_basis: [{ label: "DEPOSIT_DOCUMENT_HELD", basis_type: "LEGAL_VIOLATION" }],
        severity: "HIGH",
        explanation: "Hành vi giữ bản chính văn bằng trái luật.",
        evidence_status: "SUPPORTED",
        citation_ids: ["BLLD2019:art17:cl1"],
        related_clause_ids: ["cl_0001"],
      },
    ];
    const segments = buildSegments(canonical, clauses, risks);
    expect(segments.map((s) => s.text).join("")).toBe(canonical);
    const marked = segments.find((s) => s.risk);
    expect(marked?.text).toBe(line2);

    const display = clauseDisplayMap(clauses);
    expect(relatedLine(["cl_0001"], display)).toBe("Liên quan: Điều 1");
    const cit: Citation = {
      citation_id: "BLLD2019:art17:cl1",
      document_name: "Bộ luật Lao động 2019",
      article: "17",
      clause: "1",
      content: "Không được giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động.",
    };
    expect(citationHeading(cit)).toBe("Khoản 1 Điều 17 Bộ luật Lao động 2019");
  });
});


describe("NHÓM 6", () => {
  it("starts without a role or file and disables submit", () => {
    const html = renderToStaticMarkup(<Upload onStart={() => {}} onSelectRole={() => {}} />);
    expect(html).toContain("Bắt đầu kiểm tra");
    expect(html).not.toContain("checked=");
    expect(html).toMatch(/<button[^>]*type="submit"[^>]*disabled/);
    expect(html).toContain("30 trang");
    expect(html).toContain("100.000");
  });

  it("shows a plain filename and indeterminate progress without a total", () => {
    mockPollState = { status: null, pollError: null, restartPolling: () => {} };
    const html = renderToStaticMarkup(<Progress sessionId="s" fileName="<a>.pdf" role="EMPLOYEE"
      onCompleted={() => {}} onReset={() => {}} />);
    expect(html).toContain("&lt;a&gt;.pdf");
    expect(html).toContain("<progress");
    expect(html).not.toContain("%");
  });

  const data = fixture as FinalResult;
  function render(result = data) {
    return renderToStaticMarkup(<Result data={result} sessionId={data.session_id} role="EMPLOYEE"
      fileName="<b>.pdf" onReset={() => {}} onSwitch={() => {}} onExport={() => {}} />);
  }

  it("locks report and text if id, version or role differs", () => {
    for (const edit of [{session_id:"older"}, {role:"EMPLOYER"}, {schema_version:"v2"}]) {
      const html = render({...data, ...edit} as FinalResult);
      expect(html).toContain("không khớp");
      expect(html).not.toContain("Xuất báo cáo");
      expect(html).not.toContain(data.risks[0].explanation);
    }
  });

  it("shows the current role, verified citation, both full notices and disabled arrows for 1 item", () => {
    const html = render();
    for (const value of ["Đang xem theo vai", "Đổi vai", "Văn bản trích xuất", "Xuất báo cáo DOCX",
      "&lt;b&gt;.pdf", data.risks[0].explanation, data.citations[0].content, DISCLAIMER, DATA_NOTICE])
      expect(html).toContain(value);
    expect(html.match(/<button[^>]*disabled/g)).toHaveLength(2);
    expect(html).not.toContain("Đề xuất sửa");
  });

  it("keeps an unverified explanation separate from a confirmed violation", () => {
    const risk = {...data.risks[0], severity:null, citation_ids: [],
      evidence_status:"INSUFFICIENT_EVIDENCE" as const};
    const html = render({...data, citations: [], risks: [risk]});
    expect(html).toContain("Đặt cọc, giữ giấy tờ");
    expect(html).toContain("Nhận định cần kiểm chứng");
    expect(html).toContain(risk.explanation);
    expect(html).not.toContain("Trái quy định pháp luật");
    expect(render()).not.toContain("Nhận định cần kiểm chứng");
  });

  it("does not label a review item or display an invented severity", () => {
    const html = render({...data, citations: [], risks: [{...data.risks[0], severity:null,
      citation_ids: [], evidence_status:"INSUFFICIENT_EVIDENCE", needs_review:true}]});
    expect(html).toContain("Cần xem xét");
    expect(html).not.toContain("Đặt cọc, giữ giấy tờ");
    expect(html).not.toContain("Trái quy định pháp luật");
  });

  it("distinguishes zero findings from no matches", () => {
    const html = render({...data, risks:[]});
    expect(html).toContain("Không phát hiện rủi ro trong phạm vi phân tích");
    expect(html).not.toContain("an toàn");
  });

  it("renders a clean user-friendly legal context bar without Venn jargon or raw milestone IDs", () => {
    const html = renderToStaticMarkup(
      <Result
        data={{
          ...data,
          legal_context: {
            analysis_date: "2022-01-10",
            reference_date: "2026-12-23",
            is_historical_regime: true,
            date_source: "contract_effective_from",
            active_scopes: ["common"],
            applied_documents: [
              {
                document_id: "ND90_2019",
                document_name: "Nghị định số 90/2019/NĐ-CP",
                effective_from: "2020-01-01",
                effective_to: "2022-06-30",
                status: "EXPIRED_SINCE",
                replaced_by: {
                  document_id: "ND293_2025",
                  document_name: "Nghị định số 293/2025/NĐ-CP",
                  effective_from: "2026-01-01",
                },
              },
              {
                document_id: "BLLD2019",
                document_name: "Bộ luật Lao động số 45/2019/QH14",
                effective_from: "2021-01-01",
                effective_to: null,
                status: "STILL_EFFECTIVE",
              },
            ],
            crossed_milestones: [
              {
                date: "2022-07-01",
                title: "Nghị định 38/2022/NĐ-CP thay thế Nghị định 90/2019/NĐ-CP",
                summary: "Tăng lương tối thiểu vùng theo tháng và lần đầu quy định mức lương tối thiểu theo giờ.",
              },
            ],
          },
        }}
        sessionId={data.session_id}
        role="EMPLOYEE"
        fileName="hd-2022.pdf"
        onReset={() => {}}
        onSwitch={() => {}}
        onReanalyzeDate={() => {}}
        onExport={() => {}}
      />
    );
    expect(html).toContain("10/01/2022");
    expect(html).toContain("1 văn bản đã thay đổi hiện nay");
    expect(html).toContain("So sánh luật hiện hành");
    expect(html).toContain("Chi tiết khung pháp lý");
    expect(html).toContain('class="confirm-dialog"');
    expect(html).not.toContain("Venn");
    expect(html).not.toContain("ND38_2022_MIN_WAGE");
  });
});

describe("deployment notices", () => {
  it("keeps unknown configuration explicit", () => {
    const html = renderToStaticMarkup(<Notices/>);
    expect(html).toContain("Chưa xác định");
    expect(html).not.toContain("60 phút");
  });

  it.each([["sample","dữ liệu mẫu"],["fake","mô phỏng"],["local","cục bộ"],["gemini","Gemini"]] as const)
    ("states actual %s mode and server TTL", (mode,label) => {
      const html = renderToStaticMarkup(<RuntimeContext.Provider value={{mode,ttl_minutes:9}}>
        <Notices/>
      </RuntimeContext.Provider>);
      expect(html).toContain(label);
      expect(html).toContain("9 phút");
      expect(html).not.toContain("60 phút");
    });
});
