import { memo, useCallback, useContext, useId, useEffect, useMemo, useRef, useState } from "react";
import { USE_MOCK } from "../api/client";
import type { FinalResult, LegalContext, RiskResult, Role } from "../api/types";
import { officialLaw, citationHeading, clauseDisplayMap } from "../lib/display";
import { labelName } from "../lib/labels";
import { messageFor } from "../lib/messages";
import { buildRiskView, FILTERS, group, matchesSession, type RiskFilter } from "../lib/riskView";
import { buildSegments, type TextSegment } from "../lib/segments";
import { mismatch } from "../lib/sessionFlow";
import { Icon, Notices, roles, RuntimeContext } from "./Common";

interface Props {
  sessionId: string;
  data: FinalResult;
  role: Role;
  fileName: string;
  initialId?: string | null;
  initialFilter?: RiskFilter;
  onReset: () => void;
  onSwitch: (active: string | null, filter: RiskFilter) => void;
  onReanalyzeDate?: (analysisDate: string | undefined, active: string | null, filter: RiskFilter) => void;
  onExport: () => void;
  onExportPdf?: () => void;
  exporting?: boolean;
}

export default function Result(props: Props) {
  const {data,sessionId,role} = props;
  const valid = useMemo(() => matchesSession(data,sessionId,role), [data,sessionId,role]);
  if (!valid) return <main className="wrap"><p role="alert">{mismatch}</p>
    <button onClick={props.onReset}>Kết thúc phiên</button></main>;
  return <Review key={sessionId} {...props}/>;
}

function Review({data,role,fileName,initialId,initialFilter,onReset,onSwitch,onReanalyzeDate,onExport,onExportPdf,exporting}: Props) {
  const runtime = useContext(RuntimeContext);
  const simulation = USE_MOCK ? "Mô phỏng trong trình duyệt"
    : runtime?.mode === "sample" ? "Dữ liệu mẫu"
    : runtime?.mode === "fake" ? "Mô hình mô phỏng" : null;
  const [filter, setFilter] = useState<RiskFilter>(initialFilter ?? "ALL");
  const [selected,setSelected] = useState(initialId ?? null);
  const {counts,items,activeId} = useMemo(() => buildRiskView(data, filter, selected), [data,filter,selected]);
  const index = items.findIndex(r => r.clause_id === activeId);
  const active = items[index];
  const display = useMemo(() => clauseDisplayMap(data.clauses), [data]);
  const segments = useMemo(() => buildSegments(data.canonical_text,data.clauses,data.risks), [data]);
  const source = useRef<HTMLDivElement>(null);
  const tabs = useRef<HTMLElement>(null);
  const analysis = useRef<HTMLElement>(null);
  const confirmRef = useRef<HTMLDialogElement>(null);
  const confirmHeadingId = useId();
  const [confirmAction, setConfirmAction] = useState<{
    badge: string;
    title: string;
    body: string;
    note: string;
    confirmLabel: string;
    onConfirm: () => void;
  } | null>(null);
  const related = active?.related_clause_ids ?? [];

  useEffect(() => {
    const dlg = confirmRef.current;
    if (!dlg) return;
    if (confirmAction && !dlg.open && typeof dlg.showModal === "function") {
      dlg.showModal();
    } else if (!confirmAction && dlg.open) {
      dlg.close();
    }
  }, [confirmAction]);

  const locate = useCallback((id: string | null, reveal = true) => {
    const box = source.current;
    if (!box) return;
    const span = Array.from(box.children).find(s => s.getAttribute("data-id") === id);
    if (!span || !id) { box.scrollTop = 0; return; }
    const inset = Math.max(0, (box.clientHeight - span.clientHeight) / 2);
    const nextTop = box.scrollTop + span.getBoundingClientRect().top - box.getBoundingClientRect().top - inset;
    if (typeof box.scrollTo === "function") box.scrollTo({top: nextTop, behavior: "smooth"});
    else box.scrollTop = nextTop;
    if (reveal) {
      const target = span instanceof HTMLElement && span.hasAttribute("tabindex") ? span : box;
      target.focus({preventScroll:true});
      box.scrollIntoView({behavior:"smooth", block:"nearest"});
    }
  }, []);

  useEffect(() => {
    function align() {
      locate(activeId, false);
      const tab = tabs.current?.querySelector<HTMLElement>('[aria-current="true"]');
      if (tab && tabs.current) {
        const nextLeft = tab.offsetLeft - (tabs.current.clientWidth - tab.offsetWidth)/2;
        if (typeof tabs.current.scrollTo === "function") tabs.current.scrollTo({left: nextLeft, behavior: "smooth"});
        else tabs.current.scrollLeft = nextLeft;
      }
    }
    align();
    let width = window.innerWidth;
    function onResize() {
      if (window.innerWidth === width) return;
      width = window.innerWidth;
      align();
    }
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [activeId,filter,locate]);

  const choose = useCallback((id:string) => {
    setSelected(id);
    locate(id, false);
  }, [locate]);

  function switchRole() {
    const next = roles[role === "EMPLOYEE" ? "EMPLOYER" : "EMPLOYEE"];
    setConfirmAction({
      badge: "Đổi góc nhìn rà soát",
      title: `Chuyển sang vai ${next}?`,
      body: `Hệ thống sẽ phân tích lại hợp đồng dưới góc nhìn bảo vệ quyền lợi của ${next}.`,
      note: "Một phiên phân tích mới sẽ được khởi tạo và thay thế kết quả hiện tại.",
      confirmLabel: `Phân tích theo vai ${next}`,
      onConfirm: () => onSwitch(activeId, filter),
    });
  }

  function requestCompareDate(dateStr: string | undefined) {
    if (!onReanalyzeDate) return;
    const isCurrent = Boolean(dateStr);
    const label = dateStr ? `luật hiện hành (${formatVnDate(dateStr)})` : "mốc ngày tự nhận trên hợp đồng";
    setConfirmAction({
      badge: isCurrent ? "Đối chiếu pháp luật hiện hành" : "Khôi phục mốc thời gian",
      title: isCurrent ? `Rà soát lại theo luật hiện hành (${formatVnDate(dateStr)})?` : "Quay lại mốc ngày trên hợp đồng?",
      body: isCurrent
        ? `Hệ thống sẽ áp dụng khung pháp luật đang có hiệu lực tại ngày ${formatVnDate(dateStr)} để đối chiếu lại toàn bộ điều khoản trong hợp đồng này.`
        : `Hệ thống sẽ rà soát lại hợp đồng theo ${label}.`,
      note: "Tệp hợp đồng hiện tại sẽ được phân tích lại trong một phiên mới.",
      confirmLabel: isCurrent ? "Đối chiếu luật hiện hành" : "Phân tích lại",
      onConfirm: () => onReanalyzeDate(dateStr, activeId, filter),
    });
  }

  return <main className="wrap result">
    <header className="heading">
      <div className="heading-main">
        <h1 tabIndex={-1}>Kết quả rà soát{simulation && <span className="simulation">{simulation}</span>}</h1>
        <div className="meta">
          <span className="filename" title={fileName}>{fileName}</span>
          <span className="meta-sep" aria-hidden="true">·</span>
          <span className="role-inline">Đang xem theo vai <b>{roles[role]}</b></span>
          <button className="link switch-role-btn" disabled={exporting} onClick={switchRole}>Đổi vai ⇄</button>
        </div>
      </div>
      <div className="actions">
        <button className="link end-session-btn" onClick={onReset}>Kết thúc phiên</button>
        {onExportPdf && <button className="outline" onClick={onExportPdf} disabled={exporting}><Icon name="download"/>{exporting ? "Đang xuất…" : "Xuất PDF"}</button>}
        <button onClick={onExport} disabled={exporting}><Icon name="download"/>{exporting ? "Đang xuất…" : "Xuất báo cáo DOCX"}</button>
      </div>
    </header>
    {import.meta.env.MODE === "draft" && data.schema_version === "final_result_v1" &&
      <p className="draft-unavailable" role="status">Phiên này không có đề xuất sửa. Máy chủ chỉ trả kết quả rà soát.</p>}
    {data.legal_context && <LegalContextBar ctx={data.legal_context} disabled={exporting}
      onCompareDate={onReanalyzeDate ? requestCompareDate : undefined}/>}
    <dialog
      ref={confirmRef}
      className="confirm-dialog"
      aria-labelledby={confirmHeadingId}
      onCancel={e => { e.preventDefault(); setConfirmAction(null); }}
      onClick={e => { if (e.target === confirmRef.current) setConfirmAction(null); }}
    >
      {confirmAction && (
        <div className="confirm-dialog-body">
          <span className="confirm-dialog-badge">{confirmAction.badge}</span>
          <h2 id={confirmHeadingId}>{confirmAction.title}</h2>
          <p className="confirm-dialog-desc">{confirmAction.body}</p>
          <p className="confirm-dialog-note">{confirmAction.note}</p>
          <div className="actions">
            <button type="button" className="outline" onClick={() => setConfirmAction(null)}>Hủy bỏ</button>
            <button type="button" onClick={() => {
              const fn = confirmAction.onConfirm;
              setConfirmAction(null);
              fn();
            }}>{confirmAction.confirmLabel}</button>
          </div>
        </div>
      )}
    </dialog>
    <div className="filters" role="group" aria-label="Mức rủi ro">
      <strong>Mức rủi ro</strong>
      {(Object.keys(FILTERS) as RiskFilter[]).map(key =>
        (counts[key] || !["REVIEW","INSUFFICIENT"].includes(key)) ?
        <button key={key} data-tone={key} aria-pressed={filter===key} onClick={() => {
          setFilter(key); setSelected(null);
        }}>{FILTERS[key]} <b>{counts[key]}</b></button> : null)}
    </div>
    <nav className="tabs" ref={tabs} aria-label="Điều khoản cần lưu ý" onKeyDown={e => {
      if (e.altKey || e.metaKey || e.ctrlKey) return;
      const target = e.key === "Home" ? 0 : e.key === "End" ? items.length-1 :
        e.key === "ArrowLeft" ? index-1 : e.key === "ArrowRight" ? index+1 : null;
      if (target === null) return;
      e.preventDefault();
      if (!items[target]) return;
      choose(items[target].clause_id);
      (e.currentTarget.children[target] as HTMLElement).focus({preventScroll:true});
    }}>
      {items.map(r => {
        const name = display.get(r.clause_id) ?? r.clause_id;
        const title = r.needs_review ? FILTERS.REVIEW : r.risk_labels.map(labelName).join(", ");
        const splitAt = name.lastIndexOf(" ");
        return <button key={r.clause_id} tabIndex={activeId===r.clause_id ? 0 : -1} aria-current={activeId===r.clause_id} data-tone={group(r)}
          title={`${name}: ${title}`}
          aria-label={name + ", " + title + ", " + FILTERS[group(r)]} onClick={() => choose(r.clause_id)}>
          <small>{splitAt > 0 ? name.slice(0,splitAt) : ""}</small>
          <b>{splitAt > 0 ? name.slice(splitAt+1) : name}</b><span>{title}</span>
        </button>;
      })}
    </nav>
    <div className="split">
      <section className="panel">
        <div className="panel-head"><h2><Icon name="file"/>Văn bản trích xuất</h2>
          <button className="link" onClick={() => locate(null)}>Xem từ đầu</button></div>
        <div className="canonical-box" ref={source} tabIndex={0} aria-label="Văn bản trích xuất" role="region">
          {segments.map(segment => <ClauseText key={segment.key} segment={segment}
            related={!!segment.clauseId && related.includes(segment.clauseId)}
            active={segment.clauseId===activeId} filter={filter} choose={choose}/>)}
        </div>
        {active && <button className="link read-analysis" onClick={() => {
          const article = analysis.current?.querySelector("article");
          article?.focus({preventScroll:true});
          article?.scrollIntoView({block:"start"});
        }}>Đọc phân tích ↓</button>}
      </section>
      <section ref={analysis} className="panel analysis" aria-label="Phân tích điều khoản">
        <div className="panel-head"><h2><Icon name="book"/>Phân tích điều khoản</h2>
          {active && <span className="badge" data-tone={group(active)}>
            {active.severity ? "Rủi ro " + FILTERS[group(active)].toLocaleLowerCase("vi") : FILTERS[group(active)]}
          </span>}
        </div>
        {active ? <>
          <Card key={active.clause_id} risk={active} data={data} display={display} locate={locate}/>
          <footer>
            <button className="link" onClick={() => locate(activeId)}>Về điều khoản</button>
            <button aria-label="Khoản trước" className="outline" disabled={index===0}
              onClick={() => choose(items[index-1].clause_id)}>←</button>
            <span aria-live="polite">{index+1} / {items.length}</span>
            <button aria-label="Khoản tiếp theo" className="outline" disabled={index===items.length-1}
              onClick={() => choose(items[index+1].clause_id)}>→</button>
          </footer>
        </> : <p className="empty" role="status">{counts.ALL ?
          "Không có điều khoản phù hợp với bộ lọc." : "Không phát hiện rủi ro trong phạm vi phân tích"}</p>}
      </section>
    </div>
    <Notices compact/>
  </main>;
}

// Avoid reconciling the full contract when the user moves by one warning.
const ClauseText = memo(function ClauseText({segment,related,active,filter,choose}: {
  segment: TextSegment; related: boolean; active: boolean; filter: RiskFilter; choose: (id:string) => void;
}) {
  const {clauseId:id,risk,text} = segment;
  if (!id || !risk || (filter !== "ALL" && group(risk) !== filter)) {
    return <span data-id={id} className={related ? "context" : ""}>{text}</span>;
  }
  return <mark data-id={id} data-tone={group(risk)} className={related ? "hl context" : "hl"}
    aria-pressed={active} tabIndex={active ? 0 : -1} role="button" onClick={() => choose(id)}
    onKeyDown={e => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(id); }
    }}>{text}</mark>;
});

function Card({risk,data,display,locate}: {
  risk: RiskResult; data: FinalResult; display: Map<string,string>; locate: (id:string)=>void;
}) {
  const clause = data.clauses.find(c => c.clause_id === risk.clause_id);
  const topics = risk.risk_labels.map(labelName);
  const bases = [...new Set(risk.risk_basis.map(b => labelName(b.basis_type)))];
  return <article aria-live="polite" tabIndex={0}>
    <div className="details">
      <button className="link" onClick={() => locate(risk.clause_id)}>{display.get(risk.clause_id) ?? risk.clause_id}</button>
      {!risk.needs_review && <>
        {clause ? <> · {clause.clause_labels.map(labelName).join(", ")}</> : null}
        {risk.severity && " · " + bases.join(", ")}</>}
      {risk.related_clause_ids?.map(id => <button key={id} className="link" onClick={() => locate(id)}>
        Liên quan {(display.get(id) ?? id).toLocaleLowerCase("vi")}
      </button>)}
    </div>
    <h3>{risk.needs_review ? FILTERS.REVIEW : topics.join(" · ")}</h3>
    {!risk.severity && <p>{messageFor(risk.needs_review ? "NEEDS_REVIEW":"INSUFFICIENT_EVIDENCE")}</p>}
    <strong>{!risk.severity && !risk.needs_review ? "Nhận định cần kiểm chứng" : "Vì sao cần lưu ý?"}</strong>
    <p>{risk.explanation}</p>
    {risk.citation_ids.map(id => {
      const source = data.citations.find(c => c.citation_id===id);
      return source ? <Source key={id} source={source}/> : null;
    })}
    {risk.recommendation && <Draft value={risk.recommendation}/>}
    {clause && <details className="original-quote-fold"><summary>Nguyên văn điều khoản trong hợp đồng</summary><blockquote>{clause.original_text}</blockquote></details>}
  </article>;
}

function Draft({value}: {value: NonNullable<RiskResult["recommendation"]>}) {
  const [status, setStatus] = useState("");
  const text = useRef<HTMLQuoteElement>(null);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value.suggested_text);
      setStatus("Đã sao chép câu sửa.");
    } catch {
      if (!text.current) return;
      const range = document.createRange();
      range.selectNodeContents(text.current);
      const selection = window.getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
      setStatus(selection?.toString() === value.suggested_text
        ? "Hãy sao chép phần văn bản đã chọn bằng Ctrl+C hoặc menu Sao chép."
        : "Hãy chọn câu sửa phía trên và dùng menu Sao chép.");
    }
  }
  return <section className="draft-copy">
    <strong>Đề xuất sửa</strong>
    <p>{value.action}</p>
    <blockquote ref={text}>{value.suggested_text}</blockquote>
    <button className="link" onClick={copy}>Sao chép đề xuất</button>
    <small role="status">{status || "Câu chữ tham khảo, chưa thay đổi hợp đồng."}</small>
  </section>;
}

function Source({source}: {source: FinalResult["citations"][number]}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const href = officialLaw(source);
  return <>
    <button className="link law" aria-haspopup="dialog" onClick={() => dialog.current?.showModal()}>
      <Icon name="book"/>{citationHeading(source)} ↗
    </button>
    <dialog ref={dialog} aria-labelledby={title}>
      <small>Trích dẫn từ dữ liệu phân tích</small>
      <h2 id={title}>{citationHeading(source)}</h2>
      <blockquote>{source.content}</blockquote>
      {href && <a href={href} target="_blank" rel="noopener noreferrer">
        Đối chiếu toàn văn 18/VBHN-VPQH trên Cổng Thông tin điện tử Chính phủ ↗
      </a>}
      <form method="dialog" className="actions"><button>Đóng</button></form>
    </dialog>
  </>;
}

const DATE_SOURCE_LABELS: Record<string, string> = {
  contract_signed_date: "tự nhận theo ngày ký hợp đồng",
  contract_effective_from: "tự nhận theo ngày bắt đầu hiệu lực",
  manual_override: "mốc ngày bạn chọn",
  fallback_analysis_date: "mốc hiện hành mặc định",
};

const MILESTONE_FALLBACK: Record<string, { date: string; title: string; summary: string }> = {
  ND157_2018_MIN_WAGE: {
    date: "2019-01-01",
    title: "Nghị định 157/2018/NĐ-CP thay thế Nghị định 141/2017/NĐ-CP",
    summary: "Điều chỉnh tăng mức lương tối thiểu vùng áp dụng trong năm 2019 (Vùng I: 4.180.000 đ/tháng).",
  },
  ND90_2019_MIN_WAGE: {
    date: "2020-01-01",
    title: "Nghị định 90/2019/NĐ-CP thay thế Nghị định 157/2018/NĐ-CP",
    summary: "Điều chỉnh tăng mức lương tối thiểu vùng áp dụng từ 01/01/2020 đến 30/06/2022 (Vùng I: 4.420.000 đ/tháng).",
  },
  ND28_2020_SANCTIONS: {
    date: "2020-04-15",
    title: "Nghị định 28/2020/NĐ-CP thay thế Nghị định 95/2013/NĐ-CP & Nghị định 88/2015/NĐ-CP",
    summary: "Thay đổi khung xử phạt vi phạm hành chính về hợp đồng lao động, tiền lương và bảo hiểm xã hội.",
  },
  BLLD2019_EFFECTIVE: {
    date: "2021-01-01",
    title: "Bộ luật Lao động 2019 (45/2019/QH14) thay thế Bộ luật Lao động 2012 (10/2012/QH13)",
    summary: "Bãi bỏ hợp đồng mùa vụ dưới 12 tháng, bổ sung thử việc tối đa 180 ngày cho người quản lý doanh nghiệp và mở rộng quyền đơn phương chấm dứt của người lao động.",
  },
  ND12_2022_SANCTIONS: {
    date: "2022-01-17",
    title: "Nghị định 12/2022/NĐ-CP thay thế Nghị định 28/2020/NĐ-CP",
    summary: "Tăng mức xử phạt vi phạm hành chính đối với hành vi giữ bản chính giấy tờ, đặt cọc trái luật, trả lương chậm hoặc vi phạm thời giờ làm việc.",
  },
  ND38_2022_MIN_WAGE: {
    date: "2022-07-01",
    title: "Nghị định 38/2022/NĐ-CP thay thế Nghị định 90/2019/NĐ-CP",
    summary: "Tăng lương tối thiểu vùng theo tháng (Vùng I: 4.680.000 đ/tháng) và lần đầu quy định mức lương tối thiểu theo giờ.",
  },
  ND13_2023_PERSONAL_DATA: {
    date: "2023-07-01",
    title: "Nghị định 13/2023/NĐ-CP về Bảo vệ dữ liệu cá nhân có hiệu lực",
    summary: "Lần đầu đặt chuẩn bắt buộc về sự đồng ý, mục đích xử lý và bảo vệ dữ liệu cá nhân của người lao động.",
  },
  ND74_2024_MIN_WAGE: {
    date: "2024-07-01",
    title: "Nghị định 74/2024/NĐ-CP thay thế Nghị định 38/2022/NĐ-CP",
    summary: "Tăng lương tối thiểu vùng từ 01/07/2024 (Vùng I: 4.960.000 đ/tháng; 23.800 đ/giờ).",
  },
  BHXH2024_BHYT2024_CD2024: {
    date: "2025-07-01",
    title: "Luật BHXH 2024, Luật BHYT sửa đổi 2024 & Luật Công đoàn 2024 thay thế/sửa đổi các luật 2012–2014",
    summary: "Mở rộng đối tượng tham gia BHXH bắt buộc, thay mức lương cơ sở bằng mức tham chiếu và cập nhật quy định về BHYT, công đoàn.",
  },
  ND219_2025_FOREIGN_WORKERS: {
    date: "2025-08-07",
    title: "Nghị định 219/2025/NĐ-CP thay thế Nghị định 152/2020/NĐ-CP & Nghị định 70/2023/NĐ-CP",
    summary: "Đổi mới quy định về giấy phép lao động và điều kiện tuyển dụng người lao động nước ngoài tại Việt Nam.",
  },
  ND293_2025_BVDLCN2025_VL2025: {
    date: "2026-01-01",
    title: "Nghị định 293/2025/NĐ-CP, Luật Bảo vệ dữ liệu cá nhân 2025 & Luật Việc làm 2025 có hiệu lực",
    summary: "Áp dụng mức lương tối thiểu vùng mới năm 2026 (Vùng I: 5.310.000 đ/tháng), thay thế Nghị định 74/2024/NĐ-CP, Nghị định 13/2023/NĐ-CP và Luật Việc làm 2013.",
  },
  TTNCN2025_EFFECTIVE: {
    date: "2026-07-01",
    title: "Luật Thuế thu nhập cá nhân 2025 (109/2025/QH15) thay thế Luật Thuế TNCN 2007",
    summary: "Áp dụng biểu thuế, mức giảm trừ và quy tắc khấu trừ thuế thu nhập cá nhân mới từ 01/07/2026.",
  },
  ND283_2026_SANCTIONS: {
    date: "2026-09-10",
    title: "Nghị định 283/2026/NĐ-CP thay thế Nghị định 12/2022/NĐ-CP",
    summary: "Áp dụng khung xử phạt vi phạm hành chính mới nhất trong lĩnh vực lao động và bảo hiểm xã hội.",
  },
};

function normalizeMilestone(m: NonNullable<LegalContext["crossed_milestones"]>[number]) {
  const code = (m.date && MILESTONE_FALLBACK[m.date]) ? m.date
    : (m.summary && MILESTONE_FALLBACK[m.summary]) ? m.summary
    : (m.title && MILESTONE_FALLBACK[m.title]) ? m.title : null;
  if (code) return MILESTONE_FALLBACK[code];
  return { date: m.date || "", title: m.title || m.summary || "", summary: m.summary || "" };
}

function formatVnDate(iso?: string | null): string {
  if (!iso || iso.length !== 10 || iso.indexOf("-") === -1) return iso ?? "";
  const [y, m, d] = iso.split("-");
  return `${d}/${m}/${y}`;
}

function LegalContextBar({ctx, disabled, onCompareDate}: {
  ctx: LegalContext;
  disabled?: boolean;
  onCompareDate?: (dateStr: string | undefined) => void;
}) {
  const [open, setOpen] = useState(false);
  const docs = ctx.applied_documents ?? [];
  const expiredDocs = docs.filter(d => d.status === "EXPIRED_SINCE");
  const activeDocs = docs.filter(d => d.status !== "EXPIRED_SINCE");
  const milestones = (ctx.crossed_milestones ?? []).map(normalizeMilestone);
  const newerLaws = ctx.newer_laws_now ?? [];

  // Combine directly relevant transitions & newer-law updates without duplicates (keep clean & concise)
  const impactItems: { key: string; date: string; title: string; summary: string; kind: "transition" | "newer" }[] = [];
  const seenKeys = new Set<string>();
  for (const m of milestones) {
    const k = `${m.date}|${m.title.slice(0, 24)}`;
    if (seenKeys.has(k)) continue;
    seenKeys.add(k);
    impactItems.push({ key: k, date: m.date, title: m.title, summary: m.summary, kind: "transition" });
  }
  for (const n of newerLaws) {
    const dupDate = impactItems.some(it => it.date === n.effective_from && (
      it.title.toLowerCase().includes(n.title.slice(0, 14).toLowerCase()) ||
      n.title.toLowerCase().includes("bộ luật lao động 2019") && it.title.toLowerCase().includes("bộ luật lao động 2019") ||
      n.title.toLowerCase().includes("293/2025") && it.title.toLowerCase().includes("293/2025") ||
      n.title.toLowerCase().includes("bhxh 2024") && it.title.toLowerCase().includes("bhxh 2024")
    ));
    if (dupDate) continue;
    const k = `${n.effective_from}|${n.title.slice(0, 24)}`;
    if (seenKeys.has(k)) continue;
    seenKeys.add(k);
    impactItems.push({ key: k, date: n.effective_from, title: n.title, summary: n.summary, kind: "newer" });
  }

  const sourceLabel = DATE_SOURCE_LABELS[ctx.date_source] ?? ctx.date_source;
  const docCount = docs.length || ctx.active_document_count || 0;
  const hasDetails = docs.length > 0 || impactItems.length > 0;
  const canCompareCurrent = Boolean(onCompareDate && ctx.is_historical_regime && ctx.reference_date);
  const canRestoreAuto = Boolean(onCompareDate && ctx.date_source === "manual_override");

  const summaryNote = expiredDocs.length > 0
    ? `${expiredDocs.length} văn bản đã thay đổi hiện nay`
    : milestones.length > 0
      ? `đi qua ${milestones.length} mốc đổi luật`
      : docCount > 0
        ? `${docCount} văn bản áp dụng`
        : sourceLabel;

  return <section className={`legal-context-bar${open ? " is-open" : ""}`} aria-label="Khung pháp lý áp dụng">
    <div className="lc-summary-row">
      <div className="lc-summary-main">
        <span className={`lc-dot${expiredDocs.length > 0 || milestones.length > 0 ? " is-warn" : ""}`} aria-hidden="true"/>
        <span className="lc-date-pill">Mốc pháp lý <b>{formatVnDate(ctx.analysis_date)}</b></span>
        <span className="lc-sep" aria-hidden="true">·</span>
        <span className={`lc-note${expiredDocs.length > 0 || milestones.length > 0 ? " is-warn" : ""}`} title={sourceLabel}>{summaryNote}</span>
      </div>
      <div className="lc-summary-actions">
        {canCompareCurrent && (
          <button type="button" className="link lc-compare-btn" disabled={disabled}
            title={`Rà soát lại theo luật hiện hành (${formatVnDate(ctx.reference_date)})`}
            onClick={() => onCompareDate?.(ctx.reference_date)}>
            So sánh luật hiện hành ⇄
          </button>
        )}
        {canRestoreAuto && (
          <button type="button" className="link lc-compare-btn" disabled={disabled}
            onClick={() => onCompareDate?.(undefined)}>
            Về mốc ngày hợp đồng ↺
          </button>
        )}
        {hasDetails && (
          <button type="button" className="outline lc-toggle-btn" aria-expanded={open}
            onClick={() => setOpen(v => !v)}>
            <span>{open ? "Thu gọn" : "Chi tiết khung pháp lý"}</span>
            <span className="lc-chevron" aria-hidden="true"><Icon name="chevron"/></span>
          </button>
        )}
      </div>
    </div>

    {hasDetails && (
      <div className="lc-drawer-wrap" aria-hidden={!open}>
        <div className="lc-drawer-inner">
          <div className="lc-drawer">
            {docs.length > 0 && (
              <div className="lc-col">
                <h3>Văn bản áp dụng trực tiếp ({formatVnDate(ctx.analysis_date)})</h3>
                {expiredDocs.length > 0 && (
                  <div className="lc-group">
                    <p className="lc-group-title lc-expired-title">Đã hết hiệu lực / được thay thế ở hiện tại</p>
                    <ul className="lc-doc-list">
                      {expiredDocs.map(d => (
                        <li key={d.document_id} className="lc-doc-item is-expired">
                          <div className="lc-doc-top">
                            <span className="lc-doc-name">{d.document_name}</span>
                            <span className="lc-doc-dates">đến {formatVnDate(d.effective_to)}</span>
                          </div>
                          {d.replaced_by && (
                            <div className="lc-doc-replace">
                              → Hiện hành: <b>{d.replaced_by.document_name}</b> (từ {formatVnDate(d.replaced_by.effective_from)})
                            </div>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {activeDocs.length > 0 && (
                  <div className="lc-group">
                    <p className="lc-group-title lc-active-title">Vẫn còn hiệu lực đến hiện tại</p>
                    <ul className="lc-doc-list is-compact">
                      {activeDocs.map(d => (
                        <li key={d.document_id} className="lc-doc-item">
                          <div className="lc-doc-top">
                            <span className="lc-doc-name">{d.document_name}</span>
                            <span className="lc-doc-dates">từ {formatVnDate(d.effective_from)}</span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {impactItems.length > 0 && (
              <div className="lc-col">
                <h3>Thay đổi luật ảnh hưởng trực tiếp đến hợp đồng này</h3>
                <ul className="lc-timeline">
                  {impactItems.map(item => (
                    <li key={item.key} className={item.kind === "newer" ? "is-newer" : ""}>
                      <div className="lc-time-head">
                        {item.date && <span className="lc-time-tag">{formatVnDate(item.date)}</span>}
                        <strong>{item.title}</strong>
                      </div>
                      {item.summary && item.summary !== item.title && <p>{item.summary}</p>}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </div>
    )}
  </section>;
}
