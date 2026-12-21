// Offline browser test against a built UI. Intercept fetch before the bundle starts.
// No contract, provider, backend, credentials, package installation or browser profile required.
import { createServer } from "node:http";
import { spawn } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { resolve } from "node:path";

async function exercise(fixture, variant, report) {
  const assert = (ok, description) => { if (!ok) throw Error(description); };
  const pause = () => new Promise(resolve => setTimeout(resolve, 30));
  const el = selector => document.querySelector(selector);
  const find = text => [...document.querySelectorAll("button")].find(b => b.textContent.includes(text));
  const wait = async predicate => {
    for (let i=0;i<100;i++) { if (predicate()) return; await pause(); }
    throw Error("timeout " + predicate);
  };
  const click = async button => { assert(button && !button.disabled, "missing control"); button.click(); await pause(); };
  try {
    const sessions = new Map();
    const exports = [];
    let number = 0;
    let connected = variant !== "offline";
    let failDelete = variant === "flow";
    const short = variant === "timeout" || variant === "lateSwitch";
    window.fetch = async (url, opts={}) => {
      if (url === "/api/v1/runtime-info") {
        if (!connected) throw Error("offline");
        return Response.json({mode:"sample",ttl_minutes:short ? 1 : 18});
      }
      if (url === "/api/v1/sessions") {
        const session_id = "s" + (++number);
        assert(opts.body.get("file")?.name === "Bản thảo mới.docx", "incorrect upload");
        sessions.set(session_id, opts.body.get("role"));
        return Response.json({session_id,status:"UPLOADED",created_at:new Date().toISOString()},{status:201});
      }
      const parts = url.split("/");
      const session_id = parts[4];
      const role = sessions.get(session_id);
      assert(role && url.startsWith("/api/v1/sessions/"), "unexpected network request");
      if (opts.method === "DELETE") {
        if (failDelete) {
          failDelete = false;
          return Response.json({error:{code:"INTERNAL_ERROR"}},{status:500});
        }
        sessions.delete(session_id);
        return Response.json({session_id,status:"EXPIRED",message:""});
      }
      if (parts[5] === "status" && variant === "progress") {
        return Response.json({session_id,status:"PROCESSING",stage:"CITATION_VALIDATION",updated_at:new Date().toISOString(),
          progress:{completed_units:7,total_units:8},error_code:null,manual_retry_count:0});
      }
      if (parts[5] === "status" && variant === "expired") {
        return Response.json({session_id,status:"EXPIRED",stage:null,updated_at:new Date().toISOString(),
          progress:null,error_code:null,manual_retry_count:0});
      }
      if (parts[5] === "status" && variant === "timeout") {
        return Response.json({session_id,status:"FAILED",stage:"ASSEMBLY",updated_at:new Date().toISOString(),
          progress:null,error_code:"AI_TIMEOUT",manual_retry_count:1});
      }
      if (parts[5] === "status") return Response.json({session_id,status:"COMPLETED",stage:"ASSEMBLY",
        updated_at:new Date().toISOString(),progress:null,error_code:null,manual_retry_count:0});
      if (parts[5] === "export?format=docx") {
        exports.push(session_id);
        return new Response(Uint8Array.from(atob(report),c => c.charCodeAt(0)));
      }
      assert(parts[5] === "result", "unexpected path");
      const next = structuredClone(fixture);
      next.session_id = session_id;
      next.role = role;
      next.risks[0].related_clause_ids = ["cl_0002"];
      if (role === "EMPLOYEE") {
        next.risks.push({...next.risks[0],clause_id:"cl_0002",severity:"MEDIUM",
          risk_labels:["BONUS_BENEFITS"],risk_basis:[{label:"BONUS_BENEFITS",basis_type:"AMBIGUOUS"}],
          explanation:"Chưa thể xác định tiêu chí đánh giá từ điều khoản này.",related_clause_ids:["cl_0001"]});
      } else {
        next.risks[0].explanation = "Doanh nghiệp cần kiểm tra quy trình tiếp nhận giấy tờ.";
        next.citations[0].content = "Trích dẫn minh họa của phiên thứ hai.";
      }
      if (variant === "review") {
        Object.assign(next.risks[0], {
          needs_review:true, severity:null, evidence_status:"INSUFFICIENT_EVIDENCE", citation_ids:[],
          explanation:"Chưa xác minh được nhãn và căn cứ của cảnh báo.", related_clause_ids:[],
        });
      }
      return Response.json(next);
    };
    HTMLAnchorElement.prototype.click = function () {
      assert(this.href.startsWith("blob:"), "unexpected navigation");
    };
    let confirm = true;
    window.confirm = () => confirm;
    await wait(() => el("form.upload"));
    if (!connected) {
      await wait(() => el(".notices").textContent.includes("Chưa xác định"));
      connected = true;
      window.dispatchEvent(new Event("online"));
    }
    await wait(() => el(".notices").textContent.includes("dữ liệu mẫu"));
    assert(el(".notices").textContent.includes((short ? "1" : "18") + " phút"), "wrong TTL");
    await click(find("Bắt đầu kiểm tra"));
    assert(document.activeElement.value === "EMPLOYEE", "keyboard focus missing");
    if (variant === "upload" || variant === "smallUpload") {
      await click(el('[value=EMPLOYEE]'));
      assert(document.documentElement.scrollWidth <= innerWidth,"upload overflow");
      window.parent.document.body.dataset.verdict = "OK";
      return;
    }
    const drop = async count => {
      const dataTransfer = new DataTransfer();
      for (let i=0;i<count;i++) dataTransfer.items.add(new File(["test"], "Bản thảo mới.docx"));
      el(".drop").dispatchEvent(new DragEvent("drop",{dataTransfer,bubbles:true,cancelable:true}));
      await pause();
    };
    el("input[type=file]").dispatchEvent(new Event("change",{bubbles:true}));
    const invalid = new DataTransfer();
    invalid.items.add(new File(["x"], "khonghopdong.xlsx"));
    el(".drop").dispatchEvent(new DragEvent("drop",{dataTransfer:invalid,bubbles:true,cancelable:true}));
    await pause();
    assert(el("[role=alert]")?.textContent.includes("PDF"), "unsupported extension accepted");
    await drop(2);
    assert(el("[role=alert]"), "multiple files accepted");
    await drop(1);
    assert(el('[type=submit]').disabled && !el("input:checked"), "file selected a role");
    await click(find("Bỏ tệp"));
    assert(!find("Bỏ tệp"), "file remains");
    await click(el('[value=EMPLOYEE]'));
    assert(el('[type=submit]').disabled, "missing file accepted");
    await drop(1);
    await click(el('[type=submit]'));
    if (variant === "progress") {
      await wait(() => el("progress")?.value === 88);
      assert(el("[aria-current=step]").textContent.includes("trích dẫn"), "wrong stage");
      window.parent.document.body.dataset.verdict = "OK";
      return;
    }
    if (variant === "timeout" || variant === "expired") {
      if (variant === "timeout") {
        await wait(() => find("Thử lại"));
        await new Promise(resolve => setTimeout(resolve,61000));
      }
      await wait(() => el("form.upload") && sessions.size === 0);
      assert(el("[role=alert]").textContent.includes("hết hạn"), "expiry notice missing");
      assert(!find("Bỏ tệp"), "expired file retained");
      window.parent.document.body.dataset.verdict = "OK";
      return;
    }
    await wait(() => el("article"));
    assert(el(".canonical-box").textContent === fixture.canonical_text, "source altered");
    if (variant === "review") {
      await click(find("Cần xem xét"));
      assert(el(".badge")?.dataset.tone === "REVIEW" && el("article h3")?.textContent === "Cần xem xét", "unverified label shown");
      assert(!el(".law") && !el(".context") && !el("article").textContent.includes("Điều 17"), "unverified source shown");
      await click(find("Trung bình"));
      assert(el(".law") && el(".badge")?.dataset.tone === "MEDIUM", "supported source missing");
      await click(find("Cần xem xét"));
      assert(!el(".law"), "stale law");
      await click(find("Xuất báo cáo"));
      assert(exports.join() === "s1","wrong review report");
      window.parent.document.body.dataset.verdict = "OK";
      return;
    }
    if (variant === "end") {
      await click(find("Kết thúc phiên"));
      assert(el("dialog[open] .finish") && sessions.size === 1, "premature session deletion");
      window.parent.document.body.dataset.verdict = "OK";
      return;
    }
    await click(el(".law"));
    const anchor = el("dialog[open] a");
    assert(anchor?.href === "https://vanban.chinhphu.vn/?classid=0&docid=217002&pageid=27160" &&
      anchor.target === "_blank" && anchor.rel.includes("noreferrer"), "official source");
    if (variant === "law") { window.parent.document.body.dataset.verdict = "OK"; return; }
    await click(el("dialog[open] button"));
    assert(!el("dialog[open]"), "citation still open");
    assert(el(".context"), "missing related highlight");
    await click(el('[aria-label="Khoản tiếp theo"]'));
    assert(el("footer span").textContent === "2 / 2", "navigation");
    await click(el("mark"));
    assert(el("footer span").textContent === "1 / 2", "highlight synchronization");
    await click(find("Thấp"));
    assert(el(".empty") && !el("article"), "empty filter");
    await click(find("Trung bình"));
    assert(el("footer span").textContent === "1 / 1" && el("footer .outline").disabled, "single item");
    await click(find("Xuất báo cáo"));
    assert(exports.join() === "s1", "wrong report");
    if (variant === "flow" || variant === "lateSwitch") {
      if (variant === "lateSwitch") await new Promise(resolve => setTimeout(resolve,59800));
      await click(find("Đổi vai"));
      await wait(() => el("article"));
      if (variant === "flow") {
        await wait(() => el("[role=alert]")?.textContent.includes("xóa"));
        assert(sessions.size === 2, "missing simulated delete failure");
        window.dispatchEvent(new Event("online"));
        await wait(() => sessions.size === 1 && !el("[role=alert]"));
      }
      assert(!el("[role=alert]"), "stale expiry or cleanup warning");
      assert(sessions.size === 1 && sessions.get("s2") === "EMPLOYER", "switch did not clean up");
      assert(el("article").textContent.includes("Doanh nghiệp") && el("article").textContent.includes("phiên thứ hai"),"stale data");
      await click(find("Xuất báo cáo"));
      assert(exports.join() === "s1,s2", "stale export");
      confirm = false;
      await click(find("Kết thúc phiên"));
      await click(el("dialog[open] .outline"));
      assert(!el("dialog[open]") && el("article"), "cancel ignored");
      confirm = true;
      await click(find("Đổi vai"));
      await click(find("Hủy và kết thúc"));
      await click(el("dialog[open] .finish"));
      await wait(() => el("form.upload"));
      assert(sessions.size === 0 && !el("input:checked") && !find("Bỏ tệp"),"end leaked state");
    } else if (variant !== "filtered") {
      await click(find("Tất cả"));
      await click(el("summary"));
    }
    await document.fonts.ready;
    window.scrollTo(0,0);
    assert(innerWidth === Number(frameElement.width) && innerHeight === Number(frameElement.height), "wrong viewport");
    assert(document.documentElement.scrollWidth <= innerWidth, "horizontal overflow");
    if (variant !== "flow" && variant !== "lateSwitch") {
      const source = el(".canonical-box").getBoundingClientRect();
      assert(source.height >= (innerWidth < 760 ? 190 : 335), "source panel too small " + source.height);
      const analysis = el(".analysis").getBoundingClientRect();
      assert(innerWidth < 760 ? source.bottom <= analysis.top : source.right <= analysis.left, "columns");
      assert(document.fonts.check("400 14px Lora","Điều") && document.fonts.size > 0, "missing fonts");
    }
    window.parent.document.body.dataset.verdict = "OK";
  } catch (e) { window.parent.document.body.dataset.verdict = "FAIL " + e.message; }
}

const chrome = process.env.CHROMIUM_EXECUTABLE_PATH;
if (!chrome) throw Error("Set CHROMIUM_EXECUTABLE_PATH to a local Chromium executable");
const dir = resolve("node_modules/.nhom6-test");
mkdirSync(dir,{recursive:true});
const template = readFileSync("dist/index.html","utf8");
const fixture = readFileSync("../backend/app/session/fixtures/mock_final_result_v1.json","utf8");
const report = readFileSync("scripts/fixtures/mobile-sample.docx","base64");
const cases = [["review",1280,720],["smallUpload",375,812],["progress",1280,720],["end",1280,720],["upload",1280,720],["law",1280,720],["desktop",1280,720],["filtered",1440,810],["mobile",390,844],["flow",1280,720],["expired",1280,720],["timeout",1280,720],["lateSwitch",1280,720],["offline",1280,720]];
const server = createServer((req,res) => {
  const url = new URL(req.url,"http://127.0.0.1");
  if (url.pathname === "/court.svg") {
    res.setHeader("Content-Type","image/svg+xml");
    res.end(readFileSync("dist/court.svg"));
  } else if (url.pathname === "/frame") {
    const [variant,width,height] = cases.find(([name]) => name === url.searchParams.get("variant")) ?? cases[0];
    res.setHeader("Content-Type","text/html;charset=utf-8");
    res.end('<body style="margin:0"><iframe width="'+width+'" height="'+height+'" style="border:0;display:block" src="/?variant='+variant+'"></iframe></body>');
  } else if (url.pathname === "/") {
    const variant = url.searchParams.get("variant");
    if (!cases.some(([name]) => name === variant)) { res.writeHead(404).end(); return; }
    const js = "(" + exercise.toString() + ")(" + fixture + "," + JSON.stringify(variant) + "," + JSON.stringify(report) + ")";
    res.setHeader("Content-Type","text/html;charset=utf-8");
    res.end(template.replace("</head>", "<script>" + js + "</script></head>"));
  } else if (/^\/(assets|fonts)\/[a-zA-Z0-9_.-]+\.(js|css|woff2)$/.test(url.pathname)) {
    const ext = url.pathname.split(".").pop();
    res.setHeader("Content-Type", {js:"text/javascript",css:"text/css",woff2:"font/woff2"}[ext]);
    res.end(readFileSync("dist"+url.pathname));
  } else { res.writeHead(404).end(); }
});
await new Promise(done => server.listen(0,"127.0.0.1",done));
try {
  const requested = process.argv.slice(2);
  for (const name of requested) {
    if (!cases.some(([variant]) => name === variant)) throw Error("Unknown variant " + name);
  }
  for (const [variant,width,height] of cases) {
    if (requested.length && !requested.includes(variant)) continue;
    const screenshot = resolve(dir,variant+".png");
    const profile = mkdtempSync(resolve(dir,"profile-"));
    const child = spawn(chrome, ["--headless","--hide-scrollbars","--disable-background-networking","--disable-sync",
      "--disable-extensions","--no-first-run","--disable-component-update","--no-default-browser-check",
      "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
      "--user-data-dir="+profile,"--dump-dom","--virtual-time-budget="+(["timeout","lateSwitch"].includes(variant) ? 69000 : 6000),
      "--window-size="+width+","+height,"--screenshot="+screenshot,
      "http://127.0.0.1:"+server.address().port+"/frame?variant="+variant],
      {windowsHide:true,stdio:["ignore","pipe","ignore"],timeout:20000});
    let html = "";
    child.stdout.setEncoding("utf8").on("data",part => html+=part);
    const code = await new Promise((resolve,reject) => {
      child.once("close",resolve);
      child.once("error",reject);
    });
    if (profile.startsWith(resolve(dir,"profile-"))) {
      rmSync(profile,{recursive:true,force:true,maxRetries:3});
    }
    const verdict = html.match(/<body[^>]*data-verdict="([^"]*)"/)?.[1];
    console.log(variant, width, height, "exit", code, verdict);
    if (code !== 0 || verdict !== "OK") {
      writeFileSync(resolve(dir,variant+".html"), html);
      process.exitCode = 1;
      break;
    }
  }
} finally { server.close(); }
