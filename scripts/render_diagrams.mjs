#!/usr/bin/env node
/**
 * X-14 cross-platform diagram verifier & renderer (referenced by frontend/package.json).
 *
 * Modes:
 *   node ../scripts/render_diagrams.mjs --check   Verify committed docs/diagrams/*.png & ARCHITECTURE.md Mermaid blocks.
 *   node ../scripts/render_diagrams.mjs           Run verification and re-render via local mmdc if available.
 */

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, "..");
const DIAGRAMS_DIR = path.join(ROOT, "docs", "diagrams");
const ARCH_MD = path.join(ROOT, "ARCHITECTURE.md");

const EXPECTED_PNGS = [
  "graphs.png",
  "pipeline.png",
  "retrieval.png",
  "state_machine.png",
  "system_context.png",
  "system_overall.png",
  "web_flow.png",
];

const PNG_SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function readPngDimensions(filePath) {
  const buf = fs.readFileSync(filePath);
  if (buf.length < 24 || !buf.subarray(0, 8).equals(PNG_SIG)) {
    throw new Error(`Invalid PNG header: ${filePath}`);
  }
  const width = buf.readUInt32BE(16);
  const height = buf.readUInt32BE(20);
  if (width <= 0 || height <= 0) {
    throw new Error(`Invalid PNG dimensions (${width}x${height}): ${filePath}`);
  }
  return { width, height, bytes: buf.length };
}

function extractMermaidBlocks(mdText) {
  const blocks = [];
  const regex = /```mermaid\r?\n([\s\S]*?)```/g;
  let match;
  while ((match = regex.exec(mdText)) !== null) {
    const body = match[1].trim();
    if (body.length > 0) {
      blocks.push(body);
    }
  }
  return blocks;
}

function checkAll() {
  if (!fs.existsSync(ARCH_MD)) {
    throw new Error(`Missing ${ARCH_MD}`);
  }
  const archText = fs.readFileSync(ARCH_MD, "utf-8");
  const blocks = extractMermaidBlocks(archText);
  if (blocks.length < 2) {
    throw new Error(`Expected >= 2 Mermaid blocks in ARCHITECTURE.md, found ${blocks.length}`);
  }
  const results = {};
  for (const name of EXPECTED_PNGS) {
    const fullPath = path.join(DIAGRAMS_DIR, name);
    if (!fs.existsSync(fullPath)) {
      throw new Error(`Missing diagram PNG: ${fullPath}`);
    }
    results[name] = readPngDimensions(fullPath);
  }
  return { mermaidBlocks: blocks.length, diagrams: results };
}

function tryRenderMmdFiles() {
  if (!fs.existsSync(DIAGRAMS_DIR)) return [];
  const mmdFiles = fs.readdirSync(DIAGRAMS_DIR).filter((f) => f.endsWith(".mmd"));
  if (mmdFiles.length === 0) return [];
  const rendered = [];
  for (const mmd of mmdFiles) {
    const src = path.join(DIAGRAMS_DIR, mmd);
    const dst = path.join(DIAGRAMS_DIR, mmd.replace(/\.mmd$/, ".png"));
    execFileSync("npx", ["--no-install", "@mermaid-js/mermaid-cli", "-i", src, "-o", dst], {
      stdio: "inherit",
    });
    rendered.push(dst);
  }
  return rendered;
}

const args = new Set(process.argv.slice(2));
const checkOnly = args.has("--check");

const summary = checkAll();
if (!checkOnly) {
  try {
    const rendered = tryRenderMmdFiles();
    if (rendered.length > 0) {
      summary.rendered = rendered.map((p) => path.relative(ROOT, p));
    }
  } catch (err) {
    console.warn(`mmdc unavailable locally; verified committed PNGs instead (${err.message})`);
  }
}

console.log(JSON.stringify({ status: "OK", checkOnly, ...summary }, null, 2));
