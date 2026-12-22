import { memo, useCallback, useContext, useId, useEffect, useMemo, useRef, useState } from "react";
import { USE_MOCK } from "../api/client";
import type { FinalResult, RiskResult, Role } from "../api/types";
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

function Review({data,role,fileName,initialId,initialFilter,onReset,onSwitch,onExport,onExportPdf,exporting}: Props) {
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
  const related = active?.related_clause_ids ?? [];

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
    if (window.confirm("Đổi sang vai " + next + "? Tệp sẽ được gửi lại để phân tích trong phiên mới và có thể phát sinh thêm lượt gọi AI.")) {
      onSwitch(activeId,filter);
    }
  }

  return <main className="wrap result">
    <header className="heading">
      <div>
        <h1 tabIndex={-1}>Kết quả rà soát{simulation && <span className="simulation">{simulation}</span>}</h1>
        <div className="meta">
          <span className="filename" title={fileName}>{fileName}</span>
          <span>{counts.ALL} điều khoản cần lưu ý</span>
          <span>Đang xem theo vai <b>{roles[role]}</b></span>
          <button className="link" disabled={exporting} onClick={switchRole}>Đổi vai ⇄</button>
        </div>
      </div>
      <div className="actions">
        <button className="outline" onClick={onReset}>Kết thúc phiên</button>
        {onExportPdf && <button className="outline" onClick={onExportPdf} disabled={exporting}><Icon name="download"/>{exporting ? "Đang xuất…" : "Xuất PDF"}</button>}
        <button onClick={onExport} disabled={exporting}><Icon name="download"/>{exporting ? "Đang xuất…" : "Xuất báo cáo DOCX"}</button>
      </div>
    </header>
    {import.meta.env.MODE === "draft" && data.schema_version === "final_result_v1" &&
      <p className="draft-unavailable" role="status">Phiên này không có đề xuất sửa. Máy chủ chỉ trả kết quả rà soát.</p>}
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
    <Notices/>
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
    {clause && <details><summary>Trích nguyên văn</summary><blockquote>{clause.original_text}</blockquote></details>}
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
