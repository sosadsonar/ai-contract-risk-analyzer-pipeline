"""Full-stack MS-3 Week 8 E2E demo rehearsal (FastAPI + Vite + headless Chromium + DOCX XML + INV-09/10/12).

Starts an ephemeral 1-worker FastAPI server (APP_ENV=dev, DEV_LLM_PROVIDER=fake) and Vite preview server
(VITE_USE_MOCK=false), drives real Chromium through EMPLOYEE & EMPLOYER flows on a synthetic non-BMP
Vietnamese labor contract plus an out-of-scope REJECTED flow, verifies the exported DOCX XML and SQLite
no-persistence invariants, and saves backup screenshots + receipt in a separate local output directory.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for _entry in (str(ROOT), str(ROOT / "backend")):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

from app.result.notices import DATA_NOTICE, DISCLAIMER  # noqa: E402
from docx import Document  # noqa: E402

ARCHIVED_OUT_DIR = ROOT / "docs/demo_backup/ms3_2026-12-08"
DEFAULT_OUT_DIR = ROOT / "build/ms3_rehearsal"

SYNTHETIC_NON_BMP_LINES = [
    "HỢP ĐỒNG LAO ĐỘNG",
    "Người sử dụng lao động: Công ty TNHH Ánh Dương. Người lao động: Trần Thị Minh, SĐT 0987654321.",
    "Điều 1. Công việc và địa điểm 😀",
    "Người lao động làm chuyên viên vận hành tại chi nhánh 𠀀 theo phân công của công ty.",
    "Điều 2. Thời gian thử việc",
    "Thời gian thử việc là 60 ngày với mức lương 85% lương chính.",
    "Điều 3. Giấy tờ tùy thân",
    "Công ty giữ bản chính văn bằng tốt nghiệp của người lao động trong thời gian làm việc.",
]

SYNTHETIC_REJECTED_LINES = [
    "THƯ MỜI NHẬN VIỆC",
    "Người sử dụng lao động trân trọng mời người lao động đảm nhận vị trí kỹ sư phần mềm.",
    "Điều 1. Tiền lương và phụ cấp dự kiến.",
    "Điều 2. Thời gian thử việc 60 ngày.",
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _write_docx(path: Path, lines: list[str]) -> None:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    doc.save(str(path))


def _wait_http(url: str, timeout_s: float = 25.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.3)
    raise TimeoutError(f"Service did not become ready at {url} within {timeout_s}s")


def _http_status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as err:
        return int(err.code)


def inspect_docx_xml(docx_path: Path, role: str) -> dict[str, Any]:
    """Verify required BRD/TDD report elements inside exported word/document.xml."""
    with zipfile.ZipFile(docx_path, "r") as zf:
        xml_text = zf.read("word/document.xml").decode("utf-8")
    role_name = {"EMPLOYEE": "Người lao động", "EMPLOYER": "Người sử dụng lao động"}[role]
    checks = {
        "role_matches": f"Vai trò phân tích: {role_name}" in xml_text,
        "single_notice": xml_text.count(DISCLAIMER[:40]) == 1,
        "has_non_bmp_quote_text": "giữ bản chính văn bằng" in xml_text,
        "has_disclaimer": DISCLAIMER[:40] in xml_text,
        "has_data_notice": DATA_NOTICE[:40] in xml_text,
        "has_citation_ref": ("Điều 17" in xml_text or "Bộ luật Lao động" in xml_text),
        "has_severity_or_insufficient": any(
            tok in xml_text for tok in ("Cao", "Trung bình", "Thấp", "chưa đủ căn cứ", "Chưa đủ căn cứ")
        ),
    }
    return {"bytes": docx_path.stat().st_size, "checks": checks, "all_passed": all(checks.values())}


def inspect_sqlite_no_content(db_path: Path, forbidden_fragments: list[str]) -> dict[str, Any]:
    raw = db_path.read_bytes() if db_path.is_file() else b""
    hits = [frag for frag in forbidden_fragments if frag.encode("utf-8") in raw]
    return {"db_exists": db_path.is_file(), "db_bytes": len(raw), "leaked_fragments": hits, "clean": len(hits) == 0}


def run_rehearsal(out_dir: Path = DEFAULT_OUT_DIR) -> dict[str, Any]:
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    api_port = _free_port()
    ui_port = _free_port()

    with tempfile.TemporaryDirectory(prefix="ms3_e2e_rehearsal_") as tmp:
        tmp_path = Path(tmp)
        contract_docx = tmp_path / "ms3_non_bmp_contract.docx"
        rejected_docx = tmp_path / "ms3_job_offer_rejected.docx"
        exported_docx = tmp_path / "exported_employee.docx"
        employer_docx = tmp_path / "exported_employer.docx"
        ops_db = tmp_path / "ops_metadata.sqlite3"
        _write_docx(contract_docx, SYNTHETIC_NON_BMP_LINES)
        _write_docx(rejected_docx, SYNTHETIC_REJECTED_LINES)

        be_env = os.environ.copy()
        be_env.update({
            "PYTHONPATH": os.pathsep.join(filter(None, (str(ROOT / "backend"), str(ROOT), os.getenv("PYTHONPATH")))),
            "APP_ENV": "dev",
            "DEV_LLM_PROVIDER": "fake",
            "WEB_CONCURRENCY": "1",
            "OPS_DB_PATH": str(ops_db),
            "LEGAL_CORPUS_DIR": "data/legal_corpus",
            "RATE_LIMIT_UPLOADS": "50",
            "PYTHONUTF8": "1",
        })
        be_proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app.main:app",
                "--host", "127.0.0.1", "--port", str(api_port), "--workers", "1",
            ],
            cwd=str(ROOT),
            env=be_env,
        )

        fe_env = os.environ.copy()
        fe_env.update({
            "VITE_USE_MOCK": "false",
            "VITE_API_PROXY_TARGET": f"http://127.0.0.1:{api_port}",
        })
        fe_proc = None
        try:
            fe_proc = subprocess.Popen(
                ["node", "scripts/rehearsal_server.mjs", str(ui_port), str(tmp_path / "ui")],
                cwd=str(ROOT / "frontend"),
                env=fe_env,
            )
            _wait_http(f"http://127.0.0.1:{api_port}/health")
            _wait_http(f"http://127.0.0.1:{ui_port}/")

            node_cmd = [
                "node",
                str(ROOT / "frontend/scripts/e2e_browser_inv12.mjs"),
                "--base-url", f"http://127.0.0.1:{ui_port}",
                "--contract-docx", str(contract_docx),
                "--rejected-docx", str(rejected_docx),
                "--out-dir", str(out_dir),
                "--docx-download", str(exported_docx),
                "--employer-download", str(employer_docx),
            ]
            node_out = subprocess.check_output(node_cmd, cwd=str(ROOT / "frontend"), encoding="utf-8", timeout=180)
            browser_summary = json.loads(node_out.strip().splitlines()[-1])

            emp_sid = browser_summary["employee"]["session_id"]
            empr_sid = browser_summary["employer"]["session_id"]
            emp_after_end = _http_status(f"http://127.0.0.1:{api_port}/api/v1/sessions/{emp_sid}/result")
            empr_after_end = _http_status(f"http://127.0.0.1:{api_port}/api/v1/sessions/{empr_sid}/result")

            docx_check = inspect_docx_xml(exported_docx, "EMPLOYEE")
            employer_check = inspect_docx_xml(employer_docx, "EMPLOYER")
            sqlite_check = inspect_sqlite_no_content(
                ops_db,
                [
                    "Trần Thị Minh",
                    "0987654321",
                    "giữ bản chính văn bằng",
                    "ms3_non_bmp_contract.docx",
                    "Ánh Dương",
                ],
            )
        finally:
            for proc in (fe_proc, be_proc):
                if proc is None:
                    continue
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()

    receipt = {
        "schema_version": "ms3_e2e_rehearsal_receipt_v1",
        "mode": "REAL_BROWSER_CHROMIUM_WITH_DEV_FAKE_LLM",
        "held_out_t1_t2_opened": False,
        "live_paid_llm_called": False,
        "browser": browser_summary,
        "docx_export_verification": docx_check,
        "employer_docx_export_verification": employer_check,
        "inv09_inv10_no_persistence": {
            "employee_result_http_after_end": emp_after_end,
            "employer_result_http_after_end": empr_after_end,
            "tombstone_enforced": emp_after_end in (404, 410) and empr_after_end in (404, 410),
            "sqlite_scan": sqlite_check,
        },
        "all_checks_passed": (
            browser_summary["employee"]["inv12_dom_exact_match"]
            and browser_summary["employer"]["inv12_dom_exact_match"]
            and all(browser_summary[role]["contains_non_bmp_in_canonical"] for role in ("employee", "employer"))
            and browser_summary["rejected"]["retry_button_count"] == 0
            and docx_check["all_passed"]
            and employer_check["all_passed"]
            and sqlite_check["db_bytes"] > 0
            and sqlite_check["clean"]
            and emp_after_end in (404, 410)
            and empr_after_end in (404, 410)
        ),
    }
    receipt_path = out_dir / "rehearsal_receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    receipt = run_rehearsal(args.out_dir)
    print(json.dumps({
        "all_checks_passed": receipt["all_checks_passed"],
        "browser_version": receipt["browser"]["browser_version"],
        "employee_marks": receipt["browser"]["employee"]["marks_verified"],
        "employer_marks": receipt["browser"]["employer"]["marks_verified"],
        "docx_ok": receipt["docx_export_verification"]["all_passed"]
        and receipt["employer_docx_export_verification"]["all_passed"],
        "sqlite_clean": receipt["inv09_inv10_no_persistence"]["sqlite_scan"]["clean"],
    }))
    return 0 if receipt["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
