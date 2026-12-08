import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Citation, Clause, RiskResult, StatusResponse } from "../api/types";
import { citationHeading, clauseDisplayMap, relatedLine } from "../lib/display";
import { messageFor } from "../lib/messages";
import { DATA_NOTICE, DISCLAIMER } from "../lib/notices";
import { buildSegments } from "../lib/segments";
import Upload from "./Upload";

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
    const html = renderToStaticMarkup(createElement(Upload, { onCreated: () => {} }));
    expect(html).toContain('value="EMPLOYEE"');
    expect(html).toContain('value="EMPLOYER"');
    expect(html).toContain('accept=".pdf,.docx"');
    expect(html).toContain("tối đa 10 MB");
    expect(html).toContain(DISCLAIMER);
    expect(html).toContain(DATA_NOTICE);
  });
});

describe("Progress page SSR contract (VALIDATING / REJECTED / FAILED / SESSION_NOT_FOUND)", () => {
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
