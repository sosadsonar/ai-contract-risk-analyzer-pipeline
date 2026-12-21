#!/usr/bin/env node
/**
 * Real-browser headless Chromium E2E rehearsal for MS-3 (Week 8):
 * - Drives Upload -> Progress polling -> Result for BOTH roles (EMPLOYEE & EMPLOYER)
 *   on the same synthetic Vietnamese labor contract containing non-BMP characters (😀, 𠀀).
 * - Verifies INV-12 in real Chromium UTF-16 DOM (<mark.hl> textContent matches exact code-point slice).
 * - Triggers real DOCX download via "Xuất báo cáo DOCX" and saves the downloaded binary.
 * - Clicks "Kết thúc phiên" (DELETE session) and records ended session IDs.
 * - Uploads an out-of-scope document ("THƯ MỜI NHẬN VIỆC") and verifies REJECTED screen has NO "Thử lại" button.
 * - Saves backup screenshots for MS-3 demo defense.
 */

import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

async function loadPlaywright() {
  const local = process.env.PLAYWRIGHT_MODULE_PATH;
  return import(local ? pathToFileURL(path.resolve(local)).href : "playwright");
}

function cpSlice(str, start, end) {
  return Array.from(str).slice(start, end).join("");
}

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 2) {
    const k = argv[i];
    const v = argv[i + 1];
    if (k && k.startsWith("--")) out[k.slice(2)] = v;
  }
  return out;
}

async function runRoleFlow(page, baseUrl, role, docxPath, screenshotPath, docxOutPath) {
  let lastSessionId = null;
  let lastResultPayload = null;

  const onResponse = async (res) => {
    const url = res.url();
    if (url.endsWith("/api/v1/sessions") && res.request().method() === "POST" && res.status() === 201) {
      const body = await res.json().catch(() => null);
      if (body?.session_id) lastSessionId = body.session_id;
    }
    if (url.includes("/api/v1/sessions/") && url.endsWith("/result") && res.status() === 200) {
      lastResultPayload = await res.json().catch(() => null);
    }
  };
  page.on("response", onResponse);

  await page.goto(baseUrl, { waitUntil: "networkidle" });
  await page.locator(`input[name="role"][value="${role}"]`).check();
  await page.locator('input[type="file"]').setInputFiles(docxPath);
  await page.locator('button[type="submit"]').click();

  await page.locator("h1", { hasText: "Kết quả rà soát" }).waitFor({ timeout: 30000 });
  await page.locator(".canonical-box").waitFor({ timeout: 15000 });

  const domCheck = await page.evaluate(() => {
    const box = document.querySelector(".canonical-box");
    const marks = Array.from(document.querySelectorAll(".canonical-box mark.hl")).map((el) => el.textContent || "");
    const notices = document.querySelector("aside.notices")?.textContent || "";
    const heading = document.querySelector("h1")?.textContent || "";
    return {
      heading,
      canonicalBoxText: box?.textContent || "",
      marks,
      notices,
    };
  });

  if (!lastResultPayload) {
    throw new Error(`Missing /result payload captured for role=${role}`);
  }
  if (domCheck.canonicalBoxText !== lastResultPayload.canonical_text) {
    throw new Error(
      `INV-12 DOM canonical_text mismatch for ${role}: domLen=${domCheck.canonicalBoxText.length} apiLen=${lastResultPayload.canonical_text.length}`
    );
  }

  const clauseById = new Map(lastResultPayload.clauses.map((c) => [c.clause_id, c]));
  const expectedMarks = [];
  const seen = new Set();
  const orderedClauses = [...lastResultPayload.clauses].sort((a, b) => a.start_char - b.start_char);
  const riskClauseIds = new Set(lastResultPayload.risks.map((r) => r.clause_id));
  for (const cl of orderedClauses) {
    if (riskClauseIds.has(cl.clause_id) && !seen.has(cl.clause_id)) {
      seen.add(cl.clause_id);
      expectedMarks.push(cpSlice(lastResultPayload.canonical_text, cl.start_char, cl.end_char));
    }
  }
  if (expectedMarks.length === 0) {
    throw new Error(`Expected >= 1 highlighted risk mark for ${role}`);
  }
  if (JSON.stringify(domCheck.marks) !== JSON.stringify(expectedMarks)) {
    throw new Error(
      `INV-12 DOM <mark> mismatch for ${role}: got=${JSON.stringify(domCheck.marks)} expected=${JSON.stringify(expectedMarks)}`
    );
  }

  await page.screenshot({ path: screenshotPath, fullPage: true });

  let downloadedBytes = 0;
  if (docxOutPath) {
    const [download] = await Promise.all([
      page.waitForEvent("download", { timeout: 15000 }),
      page.getByRole("button", { name: "Xuất báo cáo DOCX" }).click(),
    ]);
    await download.saveAs(docxOutPath);
    downloadedBytes = fs.statSync(docxOutPath).size;
  }

  page.once("dialog", dialog => dialog.accept());
  await Promise.all([
    page.waitForResponse(res => res.request().method() === "DELETE" && res.url().endsWith("/sessions/" + lastSessionId) && res.ok()),
    page.getByRole("button", { name: "Kết thúc phiên" }).click(),
  ]);
  await page.locator("h1", { hasText: "Đọc rõ hợp đồng." }).waitFor({ timeout: 15000 });
  page.off("response", onResponse);

  return {
    role,
    session_id: lastSessionId,
    clauses: lastResultPayload.clauses.length,
    risks: lastResultPayload.risks.length,
    marks_verified: domCheck.marks.length,
    contains_non_bmp_in_canonical: Array.from(lastResultPayload.canonical_text).some((ch) => ch.codePointAt(0) > 0xffff),
    inv12_dom_exact_match: true,
    downloaded_docx_bytes: downloadedBytes,
    screenshot: path.basename(screenshotPath),
  };
}

async function runRejectedFlow(page, baseUrl, negDocxPath, screenshotPath) {
  await page.goto(baseUrl, { waitUntil: "networkidle" });
  await page.locator('input[name="role"][value="EMPLOYEE"]').check();
  await page.locator('input[type="file"]').setInputFiles(negDocxPath);
  await page.locator('button[type="submit"]').click();

  await page.locator("h2", { hasText: "Tài liệu không hợp lệ" }).waitFor({ timeout: 30000 });
  const retryCount = await page.getByRole("button", { name: "Thử lại" }).count();
  if (retryCount !== 0) {
    throw new Error(`REJECTED screen must not render Retry button (found ${retryCount})`);
  }
  await page.screenshot({ path: screenshotPath, fullPage: true });
  return {
    status: "REJECTED",
    retry_button_count: retryCount,
    screenshot: path.basename(screenshotPath),
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const baseUrl = args["base-url"];
  const contractDocx = args["contract-docx"];
  const rejectedDocx = args["rejected-docx"];
  const outDir = args["out-dir"];
  const docxDownloadPath = args["docx-download"];

  fs.mkdirSync(outDir, { recursive: true });
  const { chromium } = await loadPlaywright();
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_EXECUTABLE_PATH });
  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      acceptDownloads: true,
    });
    const page = await context.newPage();

    const emp = await runRoleFlow(
      page,
      baseUrl,
      "EMPLOYEE",
      contractDocx,
      path.join(outDir, "employee_result.png"),
      docxDownloadPath
    );
    const empr = await runRoleFlow(
      page,
      baseUrl,
      "EMPLOYER",
      contractDocx,
      path.join(outDir, "employer_result.png"),
      args["employer-download"] || path.join(path.dirname(docxDownloadPath), "exported_employer.docx")
    );
    const rej = await runRejectedFlow(
      page,
      baseUrl,
      rejectedDocx,
      path.join(outDir, "rejected_scope.png")
    );

    console.log(
      JSON.stringify({
        browser_version: browser.version(),
        employee: emp,
        employer: empr,
        rejected: rej,
      })
    );
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
