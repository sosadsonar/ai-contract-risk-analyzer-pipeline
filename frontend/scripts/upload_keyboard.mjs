// Start Vite locally and supply its URL. No backend or real files are used.
import assert from "node:assert/strict";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE_PATH
  ? pathToFileURL(resolve(process.env.PLAYWRIGHT_MODULE_PATH)).href : "playwright");
const browser = await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE_PATH});
try {
  const page = await browser.newPage({viewport:{width:Number(process.argv[3] || 390),height:844}});
  page.setDefaultTimeout(3000);
  await page.clock.install();
  const keys = [];
  await page.route("**/api/v1/**", route => {
    const req = route.request();
    if (req.url().endsWith("/runtime-info")) return route.fulfill({json:{mode:"local",ttl_minutes:1}});
    keys.push(req.headers()["idempotency-key"]);
    return route.abort();
  });
  await page.goto(process.argv[2] ?? "http://127.0.0.1:5173");
  const button = name => page.getByRole("button",{name,exact:true});
  await page.getByRole("button",{name:/Bắt đầu kiểm tra/}).press("Enter");
  const press = key => page.keyboard.press(key);
  await press("Space");
  await press("Tab");
  const chooser = page.waitForEvent("filechooser");
  await press("Enter");
  await (await chooser).setFiles({name:"synthetic.pdf",mimeType:"application/pdf",buffer:Buffer.from("test")});
  await button("Bỏ tệp").waitFor();
  const focused = locator => locator.evaluate(node => document.activeElement === node);
  const fileFocus = await focused(button("Bỏ tệp"));
  const submit = button("Phân tích hợp đồng");
  await submit.press("Enter");
  const alert = page.locator("form.upload .alert");
  await alert.waitFor();
  const employee = page.locator("input[value=EMPLOYEE]");
  await employee.press("ArrowRight");
  await press("ArrowLeft");
  await submit.press("Enter");
  await alert.waitFor();
  await employee.press("ArrowRight");
  assert.equal(await page.locator("input[value=EMPLOYER]").isChecked(),true);
  await page.clock.fastForward(61000);
  await button("Chọn tệp").waitFor();
  const expired = await submit.isDisabled() && await page.getByText("synthetic.pdf",{exact:false}).count() === 0;
  const checks = {fileFocus, replay:keys.length === 2 && !!keys[0] && keys[0] === keys[1], expired};
  console.log(checks);
  assert.deepEqual(checks,{fileFocus:true,replay:true,expired:true});
} finally { await browser.close(); }
