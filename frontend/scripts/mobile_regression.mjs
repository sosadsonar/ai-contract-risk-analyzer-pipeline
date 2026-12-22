// Run after both builds. Playwright is external to the app and all responses stay local.
import assert from "node:assert/strict";
import {readFileSync, mkdirSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE_PATH
  ? pathToFileURL(resolve(process.env.PLAYWRIGHT_MODULE_PATH)).href : "playwright");
const browser = await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE_PATH});
const fixture = JSON.parse(readFileSync("../backend/app/session/fixtures/mock_final_result_v1.json","utf8"));
const out = "node_modules/.mobile-review";
mkdirSync(out,{recursive:true});
const sizes = [[320,640],[375,812],[390,844],[430,932],[768,1024],[1024,768],[1366,768],[1440,900],[1920,1080],[844,390],[640,320]];
const sample = readFileSync("scripts/fixtures/mobile-sample.docx");
// Use a ZIP comment to distinguish the downloaded bytes without modifying the document.
function reportFor(id,role){
  const tag=Buffer.from(id+"-"+role);
  const bytes=Buffer.concat([sample,tag]);
  bytes.writeUInt16LE(tag.length,sample.length-2);
  return bytes;
}
const longFile = "Hợp đồng lao động " + "rất-dài-".repeat(20) + ".pdf";

function stress(data) {
  const chars = Array.from("Điều 1. 😀 𠀀 q\u0301 " + "Nội dung thử nghiệm. ".repeat(40));
  data.clauses = [];
  data.risks = [];
  let pos = 0;
  for(let i=0;i<150;i++) {
    const length = i < 100 ? 667 : 666;
    const clause_id = "cl_"+i;
    const original_text = chars.slice(0,length).join("").normalize("NFC");
    const end = pos + Array.from(original_text).length;
    data.clauses.push({...fixture.clauses[0],clause_id,original_text,start_char:pos,end_char:end});
    data.risks.push({...fixture.risks[0],clause_id});
    pos = end;
  }
  data.canonical_text = data.clauses.map(c=>c.original_text).join("");
  assert.equal(Array.from(data.canonical_text).length,100000);
}

async function run(name,width,height) {
  const draft = ["draft","mixed","missing"].includes(name);
  const page = await browser.newPage({viewport:{width,height},isMobile:name==="touch",hasTouch:name==="touch",deviceScaleFactor:name==="zoom"?2:1,acceptDownloads:name==="download"});
  const errors = [], requests = [], copies = [], roles = new Map();
  let limitedAt=0, resumedAt=0;
  let creates=0, retries=0, reads=0, delivered=0, deletes=0;
  const delayed = Promise.withResolvers();
  const arrived = Promise.withResolvers();
  page.setDefaultTimeout(5000);
  page.on("pageerror",e=>errors.push(e.message));
  page.on("dialog",d=>d.accept());
  await page.exposeFunction("recordCopy",t=>copies.push(t));
  await page.addInitScript(()=>{
    Object.defineProperty(navigator,"clipboard",{value:{writeText:async text=>{
      if(window.denyCopy) throw Error("denied");
      await window.recordCopy(text);
    }}});
  });
  const dir = draft ? "node_modules/.draft" : "dist";
  await page.route("**/*",async route=>{
    const req=route.request(), url=new URL(req.url()), p=url.pathname;
    if(url.origin!=="http://localhost") return route.abort();
    if(p==="/" || /^\/(assets|fonts)\/[\w.-]+$/.test(p) || p==="/court.svg")
      return route.fulfill({path:dir+(p==="/"?"/index.html":p)});
    if(!p.startsWith("/api/v1/")) return route.abort();
    requests.push(req.method()+" "+p+url.search);
    const send=(json,status=200)=>route.fulfill({json,status});
    if(p.endsWith("runtime-info"))return send({mode:"sample",ttl_minutes:30});
    if(p.endsWith("/sessions")){
      creates++;
      const role = req.postDataBuffer().toString().match(/name="role"\r\n\r\n(EMPLOYEE|EMPLOYER)\r\n/)?.[1];
      roles.set("s"+creates,role);
      const id = "s"+creates;
      if(name==="late" && creates===1){
        arrived.resolve();
        await delayed.promise;
      }
      if(name==="rollback" && creates===2)return send({},409);
      if(name==="busy" && creates<=2) return send({},creates===1?409:429);
      return send({session_id:id,status:"UPLOADED",created_at:new Date().toISOString()},201);
    }
    const session_id=p.split("/")[4];
    if(req.method()==="DELETE" && name==="cleanup" && ++deletes===2)return route.abort();
    if(req.method()==="DELETE")return send({session_id,status:"EXPIRED",message:""});
    if(p.endsWith("/retry")){
      retries++;
      if(name==="retryLost")return route.abort();
      if(name==="retryLimit"){
        limitedAt=performance.now();
        return route.fulfill({status:429,headers:{"Retry-After":"2"},json:{error:{code:"RATE_LIMITED"}}});
      }
    }
    if(p.endsWith("/retry")||p.endsWith("/status")){
      if(limitedAt && !resumedAt)resumedAt=performance.now();
      const status = name==="retry" || name==="retryLimit" || (name==="retryLost" && !retries)?"FAILED":name==="scan"?"REJECTED":"COMPLETED";
      return send({session_id,status,stage:"ASSEMBLY",progress:null,manual_retry_count:retries,
        updated_at:new Date().toISOString(),error_code:status==="FAILED"?"AI_TIMEOUT":status==="REJECTED"?"NO_EXTRACTABLE_TEXT":null});
    }
    if(p.endsWith("/export")){
      if(name==="expired")return send({},410);
      return route.fulfill({body:reportFor(session_id,roles.get(session_id)),contentType:"application/vnd.openxmlformats-officedocument.wordprocessingml.document"});
    }
    if(!p.endsWith("/result"))return route.abort();
    if(++reads===1 && name==="recover")return route.abort();
    const data={...structuredClone(fixture),session_id,role:roles.get(session_id)};
    if(name==="long")stress(data);
    if(draft && !(name==="mixed" && creates===2)){
      data.schema_version="final_result_v2";
      data.risks[0].recommendation={action:"Đề xuất",suggested_text:"Câu thử "+data.role};
    }
    if(name==="missing" && creates===2){
      Object.assign(data.risks[0],{severity:null,citation_ids:[],evidence_status:"INSUFFICIENT_EVIDENCE"});
      delete data.risks[0].recommendation;
      data.citations=[];
    }
    delivered=performance.now();
    return send(data);
  });
  const btn=text=>page.getByRole("button",{name:text}).first();
  const shot=part=>page.screenshot({path:out+"/"+name+"-"+part+".png"});
  const fit=async()=>assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width,name);
  try{
    await page.goto("http://localhost/");
    await page.locator(".hero").waitFor();
    await page.evaluate(()=>document.fonts.ready);
    if(name==="390"||name==="1366")await shot("home");
    await btn("Hướng dẫn").click();
    await page.keyboard.press("Escape");
    assert.ok(await btn("Hướng dẫn").evaluate(e=>e===document.activeElement));
    await btn("Bắt đầu kiểm tra").click();
    await page.keyboard.press("Space");
    await page.locator("input[type=file]").setInputFiles({name: draft?"demo.docx":longFile,
      mimeType:draft?"application/vnd.openxmlformats-officedocument.wordprocessingml.document":"application/pdf",buffer:draft?sample:Buffer.from("synthetic")});
    await fit();
    if(name==="replace"){
      await page.locator("input[type=file]").setInputFiles({name:"wrong.xlsx",mimeType:"text/plain",buffer:Buffer.from("x")});
      await page.getByRole("alert").waitFor();
      assert.equal(await page.locator(".drop").textContent().then(t=>t.includes(longFile)),true);
      assert.ok(await btn("Phân tích hợp đồng").isDisabled());
      await btn("Bỏ tệp").click();
      assert.ok(await btn("Chọn tệp").evaluate(e=>e===document.activeElement));
      return;
    }
    await btn("Phân tích hợp đồng").click();
    if(name==="late"){
      await arrived.promise;
      await btn("Hủy và kết thúc").click();
      await page.locator(".finish").click();
      await page.locator("form.upload").waitFor();
      assert.equal(await page.locator("input:checked").count(),0);
      assert.equal(await btn("Bỏ tệp").count(),0);
      await btn("Bắt đầu kiểm tra").click();
      await page.keyboard.press("Space");
      await page.locator("input[type=file]").setInputFiles({name:"second.pdf",mimeType:"application/pdf",buffer:Buffer.from("second")});
      await btn("Phân tích hợp đồng").click();
      await page.locator("article").waitFor();
      const deleted=page.waitForRequest(r=>r.method()==="DELETE" && r.url().endsWith("/sessions/s1"));
      delayed.resolve();
      await deleted;
      await page.getByText(/Chưa xác nhận/).waitFor({state:"hidden"});
      assert.equal(await page.locator(".meta span").first().textContent(),"second.pdf");
      assert.ok(!requests.some(path=>path.startsWith("GET /api/v1/sessions/s1/")));
      return;
    }
    if(name==="busy"){
      for(let i=0;i<2;i++){
        await page.locator("form.upload").waitFor();
        assert.ok(await page.locator("form.upload [role=alert]").isVisible());
        assert.equal(await btn("Phân tích hợp đồng").isEnabled(),true);
        await btn("Phân tích hợp đồng").click();
      }
    }
    if(name==="scan"){
      await page.getByText(/không trích xuất/i).waitFor();
      assert.equal(await btn("Thử lại").count(),0);
      return;
    }
    if(name==="retryLimit"){
      await btn("Thử lại").click();
      await page.getByText(/gửi yêu cầu quá nhanh/).waitFor();
      await page.waitForResponse(r=>r.url().endsWith("/status"));
      assert.ok(resumedAt-limitedAt>=1950,"Retried status before Retry-After elapsed");
      assert.equal(retries,1);
      return;
    }
    if(name==="retry"){
      for(let i=1;i<=2;i++){
        await btn("Thử lại").click();
        await page.getByText("Số lần đã thử lại "+i).waitFor();
      }
      assert.equal(await btn("Thử lại").count(),0);
      assert.equal(retries,2);
      return;
    }
    if(name==="retryLost")await btn("Thử lại").click();
    if(name==="recover")await btn("Tải lại kết quả").click();
    await page.locator("article").waitFor();
    if(name==="sample"){
      assert.match(await page.locator(".result .heading").textContent(),/Dữ liệu mẫu/);
    }
    if(name==="long"){
      console.log("100k/150 result visible (ms)",Math.round(performance.now()-delivered));
      assert.equal(await page.locator("mark").count(),150);
      assert.equal(await page.locator(".canonical-box").evaluate(e=>Array.from(e.textContent).length),100000);
      await btn("Khoản tiếp theo").click();
      const activeTab = page.locator(".tabs [aria-current=true]");
      await activeTab.focus();
      const start=performance.now();
      await page.keyboard.press("End");
      assert.ok(await page.locator(".tabs button").last().evaluate(e=>e===document.activeElement));
      console.log("jump to last (ms)",Math.round(performance.now()-start));
      await page.getByText("150 / 150",{exact:true}).waitFor();
      const aligned = () => page.locator("mark[aria-pressed=true]").evaluate(e=>
        Math.abs(e.getBoundingClientRect().top-e.parentElement.getBoundingClientRect().top)<3);
      assert.ok(await aligned());
      await page.setViewportSize({width:844,height:390});
      await page.waitForFunction(()=>Math.abs(document.querySelector("mark[aria-pressed=true]").getBoundingClientRect().top-
        document.querySelector(".canonical-box").getBoundingClientRect().top)<3);
      await page.setViewportSize({width,height});
      await page.keyboard.press("ArrowLeft");
      await page.getByText("149 / 150",{exact:true}).waitFor();
      await page.keyboard.press("Home");
      await page.getByText("1 / 150",{exact:true}).waitFor();
    }
    await fit();
    if(name==="390"||name==="1366"||name==="draft")await shot("result");
    if(name==="touch"){
      await btn("Về điều khoản").tap();
      assert.ok(await page.locator("mark[aria-pressed=true]").evaluate(e=>e===document.activeElement));
      await btn("Đọc phân tích").tap();
      assert.ok(await page.locator("article").evaluate(e=>e===document.activeElement));
    }
    await page.locator(".law").click();
    const link=page.locator("dialog[open] a");
    assert.equal(await link.getAttribute("target"),"_blank");
    assert.match(await link.getAttribute("rel"),/noopener/);
    await page.keyboard.press("Escape");
    assert.ok(await page.locator(".law").evaluate(e=>e===document.activeElement));
    if(draft){
      await btn("Sao chép đề xuất").click();
      await page.getByText("Đã sao chép câu sửa.").waitFor();
      if(name==="draft") await shot("copy");
      assert.deepEqual(copies,["Câu thử EMPLOYEE"]);
      await page.evaluate(()=>window.denyCopy=true);
      await btn("Sao chép đề xuất").click();
      await page.getByText(/Ctrl\+C/).waitFor();
      assert.equal(await page.evaluate(()=>window.getSelection().toString()),copies[0]);
      await page.setViewportSize({width:844,height:390});
    } else assert.equal(await page.locator(".draft-copy").count(),0);
    const download = async (id,role)=>{
      const event=page.waitForEvent("download");
      await btn("Xuất báo cáo").click();
      const file=await event;
      assert.equal(file.suggestedFilename(),"bao-cao-"+role.toLowerCase()+"-"+id+".docx");
      assert.deepEqual(readFileSync(await file.path()),reportFor(id,role));
    };
    if(name==="download") await download("s1","EMPLOYEE");
    else await btn("Xuất báo cáo").click();
    if(name==="expired"){
      await page.locator("form.upload").waitFor();
      assert.equal(await page.locator("article").count(),0);
      return;
    }
    await btn("Cao").click();
    await btn("Đổi vai").click();
    if(name==="rollback"){
      await page.getByText(/đang xử lý một hợp đồng khác/).waitFor();
      assert.equal(await page.locator(".filters [aria-pressed=true]").getAttribute("data-tone"),"HIGH");
      assert.equal(await page.locator(".meta b").textContent(),"Người lao động");
      assert.ok(!requests.includes("DELETE /api/v1/sessions/s1"));
      await btn("Đổi vai").click();
    }
    await page.locator(".progress").waitFor();
    assert.equal(await page.locator("article").count(),0);
    await page.locator("article").waitFor();
    assert.equal(await page.locator(".filters [aria-pressed=true]").getAttribute("data-tone"),"ALL");
    if(name==="mixed")assert.match(await page.locator(".result").textContent(),/Phiên này không có đề xuất sửa/);
    if(name==="mixed"||name==="missing"){
      assert.equal(await page.locator(".draft-copy").count(),0);
      if(name==="missing")assert.equal(await page.locator(".law").count(),0);
    }else if(draft)assert.equal(await page.locator(".draft-copy blockquote").textContent(),"Câu thử EMPLOYER");
    if(name==="download")await download("s2","EMPLOYER");
    const first=name==="busy"?"s3":"s1";
    assert.ok(requests.includes("GET /api/v1/sessions/"+first+"/export?format=docx"+(draft?"&view=draft":"")));
    assert.ok(requests.includes("GET /api/v1/sessions/"+first+"/result"+(draft?"?view=draft":"")));
    await btn("Kết thúc phiên").click();
    await page.keyboard.press("Escape");
    assert.ok(await btn("Kết thúc phiên").evaluate(e=>e===document.activeElement));
    await btn("Kết thúc phiên").click();
    await page.locator(".finish").click();
    await page.locator("form.upload").waitFor();
    if(name==="cleanup"){
      assert.doesNotMatch(await page.locator("body").textContent(),/Dữ liệu được xóa khi kết thúc phiên/);
      await btn("Thử xóa lại").click();
      await page.getByText(/Chưa xác nhận/).waitFor({state:"hidden"});
      assert.equal(deletes,3);
    }
  }finally{delayed.resolve();await page.close();assert.deepEqual(errors,[])}
}
try{
  for(const args of [...sizes.map(([w,h])=>[String(w),w,h]),["zoom",640,400],...["sample","retryLimit","download","rollback","touch","late","replace","mixed","missing","retryLost","cleanup","busy","scan","retry","recover","expired","draft","long"].map(n=>[n,390,844])]){
    if(process.argv.length>2&&!process.argv.slice(2).includes(args[0]))continue;
    await run(...args);
    console.log("PASS",args.join(" "));
  }
}finally{await browser.close()}
