"""Pre-demo runtime smoke & INV-09 restart verifier on a real 1-worker Uvicorn process.

Chạy từ thư mục gốc repo:
    python scripts/smoke_demo_runtime.py                     # offline (DevFakeClient, 0 chi phí)
    python scripts/smoke_demo_runtime.py --provider gemini   # kiểm chứng nhanh với Gemini (.env)

Kiểm tra trọn bộ điều kiện N4 trước buổi demo MS-3:
1. Khởi động tiến trình Uvicorn thật (1 worker, SQLite metadata tạm riêng biệt).
2. Xác nhận GET /health (200) và GET / đang ở chế độ `pipeline` (không phải `dev sample`).
3. Phân tích cùng một hợp đồng DOCX tổng hợp (có ký tự non-BMP và PII giả) cho CẢ HAI VAI TRÒ:
   - `EMPLOYEE`: POST -> polling /status (kiểm độ trễ từng poll <= 2s, NFR-PERF-02) -> COMPLETED
     -> GET /result (validate JSON Schema `final_result_v1`, partition code point, EV-07 app_commit)
     -> GET /export?format=docx (file .docx hợp lệ chứa disclaimer + data_notice)
     -> DELETE idempotent (200 EXPIRED x2).
   - `EMPLOYER`: chạy đầy đủ tới COMPLETED + /result + /export, giữ phiên sống trong RAM.
4. Dừng tiến trình Uvicorn #1 và khởi động tiến trình Uvicorn #2 trên cùng SQLite DB:
   - Phiên `EMPLOYER` cũ phải trả 404/410 và không chứa `canonical_text` (INV-09).
   - Quét toàn bộ byte file SQLite metadata: 0 byte chứa PII giả hoặc nội dung hợp đồng (NFR-DATA-04).
In ra JSON tóm tắt chỉ chứa số liệu/metadata (tuyệt đối không in nội dung hợp đồng hay PII).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from docx import Document
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SENTINELS = ("0912345678", "Nguyễn Văn An", "giữ bản chính văn bằng")

SYNTHETIC_LINES = (
    "HỢP ĐỒNG LAO ĐỘNG 📄",
    "Giữa người sử dụng lao động Công ty TNHH Minh Phát và người lao động Nguyễn Văn An (SĐT: 0912345678).",
    "Điều 1. Công việc và địa điểm làm việc",
    "1. Người lao động đảm nhiệm vị trí chuyên viên phân tích hệ thống tại văn phòng Hà Nội.",
    "2. Thời gian làm việc từ thứ Hai đến thứ Sáu hàng tuần theo nội quy lao động của công ty.",
    "Điều 2. Tiền lương và giấy tờ tùy thân",
    "1. Mức lương chính 15.000.000 đồng/tháng, thanh toán qua chuyển khoản vào ngày 05 hàng tháng.",
    "2. Công ty giữ bản chính văn bằng đại học của người lao động trong suốt thời gian làm việc.",
)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _build_synthetic_docx() -> bytes:
    doc = Document()
    for line in SYNTHETIC_LINES:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _start_uvicorn(port: int, db_path: Path, provider: str) -> subprocess.Popen:
    env = os.environ.copy()
    env.update(
        APP_ENV="dev",
        DEV_LLM_PROVIDER=provider,
        OPS_DB_PATH=str(db_path),
        RATE_LIMIT_HMAC_SALT="smoke-demo-runtime-salt",
        WEB_CONCURRENCY="1",
    )
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--app-dir",
            "backend",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )


def _wait_ready(proc: subprocess.Popen, base_url: str, timeout_s: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            err = proc.stderr.read() if proc.stderr else ""
            raise RuntimeError(f"Uvicorn exited prematurely (rc={proc.returncode}): {err[:400]}")
        try:
            resp = httpx.get(f"{base_url}/health", timeout=1.5)
            if resp.status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise TimeoutError(f"Uvicorn at {base_url} did not become ready within {timeout_s}s")


def _stop_uvicorn(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    if proc.stderr:
        proc.stderr.close()


def _verify_partition(result: dict) -> None:
    text = result["canonical_text"]
    assert result["offset_unit"] == "unicode_code_point"
    assert any(ord(ch) > 0xFFFF for ch in text), "Expected non-BMP character in canonical_text"
    cursor = 0
    for clause in result["clauses"]:
        start, end = clause["start_char"], clause["end_char"]
        assert start >= cursor, f"Overlapping/unordered span at {clause['clause_id']}"
        assert text[cursor:start].strip() == "", f"Non-whitespace gap before {clause['clause_id']}"
        assert start < end <= len(text), f"Invalid bounds at {clause['clause_id']}"
        assert text[start:end] == clause["original_text"], f"Span mismatch at {clause['clause_id']}"
        cursor = end
    assert text[cursor:].strip() == "", "Trailing non-whitespace characters uncovered by clauses"


def _run_role_flow(
    base_url: str,
    role: str,
    docx_bytes: bytes,
    validator: Draft202012Validator,
    *,
    delete_after: bool,
    poll_timeout_s: float,
) -> dict:
    created = httpx.post(
        f"{base_url}/api/v1/sessions",
        data={"role": role},
        files={"file": ("smoke_demo.docx", docx_bytes, DOCX_MIME)},
        timeout=15.0,
    )
    assert created.status_code == 201, f"POST /sessions failed ({created.status_code}): {created.text}"
    sid = created.json()["session_id"]

    deadline = time.monotonic() + poll_timeout_s
    max_poll_ms = 0.0
    polls = 0
    while True:
        t0 = time.perf_counter()
        st_resp = httpx.get(f"{base_url}/api/v1/sessions/{sid}/status", timeout=5.0)
        poll_ms = (time.perf_counter() - t0) * 1000.0
        max_poll_ms = max(max_poll_ms, poll_ms)
        polls += 1
        assert st_resp.status_code == 200, st_resp.text
        body = st_resp.json()
        if body["status"] == "COMPLETED":
            break
        if body["status"] in ("FAILED", "REJECTED", "EXPIRED"):
            raise RuntimeError(f"Session {sid} ({role}) ended in {body['status']}: {body.get('error_code')}")
        assert time.monotonic() < deadline, f"Polling timeout for {sid} ({role}): {body}"
        time.sleep(0.15)

    assert max_poll_ms <= 2000.0, f"Status poll exceeded NFR-PERF-02 2000ms: {max_poll_ms:.1f}ms"

    res_resp = httpx.get(f"{base_url}/api/v1/sessions/{sid}/result", timeout=10.0)
    assert res_resp.status_code == 200, res_resp.text
    result = res_resp.json()
    schema_errors = [err.message for err in validator.iter_errors(result)]
    assert not schema_errors, f"final_result_v1 schema errors: {schema_errors[:3]}"
    assert result["role"] == role
    assert result["version_pins"]["app_commit"], "Missing EV-07 app_commit pin"
    _verify_partition(result)

    exp_resp = httpx.get(f"{base_url}/api/v1/sessions/{sid}/export?format=docx", timeout=15.0)
    assert exp_resp.status_code == 200 and exp_resp.content.startswith(b"PK")
    doc_text = "\n".join(p.text for p in Document(io.BytesIO(exp_resp.content)).paragraphs)
    assert result["disclaimer"] in doc_text, "Export DOCX missing disclaimer"
    assert result["data_notice"] in doc_text, "Export DOCX missing data_notice"

    delete_idempotent = None
    if delete_after:
        d1 = httpx.delete(f"{base_url}/api/v1/sessions/{sid}", timeout=5.0)
        d2 = httpx.delete(f"{base_url}/api/v1/sessions/{sid}", timeout=5.0)
        assert d1.status_code == 200 and d1.json()["status"] == "EXPIRED"
        assert d2.status_code == 200 and d2.json()["status"] == "EXPIRED"
        delete_idempotent = True

    return {
        "session_id": sid,
        "role": role,
        "status": "COMPLETED",
        "polls": polls,
        "max_poll_ms": round(max_poll_ms, 2),
        "clauses": len(result["clauses"]),
        "risks": len(result["risks"]),
        "citations": len(result["citations"]),
        "export_docx_bytes": len(exp_resp.content),
        "schema_errors": 0,
        "app_commit": result["version_pins"]["app_commit"],
        "delete_idempotent": delete_idempotent,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Pre-demo 1-worker Uvicorn smoke + INV-09 restart verifier")
    parser.add_argument("--provider", choices=("fake", "gemini"), default="fake")
    parser.add_argument("--port", type=int, default=0, help="0 = auto-select free localhost port")
    parser.add_argument("--poll-timeout", type=float, default=60.0)
    args = parser.parse_args()

    schema = json.loads((ROOT / "ai_pipeline/schemas/final_result_v1.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    docx_bytes = _build_synthetic_docx()
    port = args.port or _free_port()
    base_url = f"http://127.0.0.1:{port}"

    with tempfile.TemporaryDirectory(prefix="smoke-demo-runtime-") as tmp:
        db_path = Path(tmp) / "ops_metadata.sqlite3"

        # Process #1: health + 2 roles (keep EMPLOYER session in RAM across restart).
        proc1 = _start_uvicorn(port, db_path, args.provider)
        try:
            _wait_ready(proc1, base_url)
            root_msg = httpx.get(f"{base_url}/", timeout=5.0).json().get("message", "")
            assert "pipeline" in root_msg, f"Expected real pipeline mode, got: {root_msg!r}"

            employee_summary = _run_role_flow(
                base_url, "EMPLOYEE", docx_bytes, validator, delete_after=True, poll_timeout_s=args.poll_timeout
            )
            employer_summary = _run_role_flow(
                base_url, "EMPLOYER", docx_bytes, validator, delete_after=False, poll_timeout_s=args.poll_timeout
            )
        finally:
            _stop_uvicorn(proc1)

        # Process #2: restart on same SQLite DB; verify INV-09 & NFR-DATA-04.
        proc2 = _start_uvicorn(port, db_path, args.provider)
        try:
            _wait_ready(proc2, base_url)
            sid = employer_summary["session_id"]
            after_result = httpx.get(f"{base_url}/api/v1/sessions/{sid}/result", timeout=5.0)
            after_status = httpx.get(f"{base_url}/api/v1/sessions/{sid}/status", timeout=5.0)
            assert after_result.status_code in (404, 410), f"Unexpected post-restart HTTP {after_result.status_code}"
            assert "canonical_text" not in after_result.text
            for sentinel in SENTINELS:
                assert sentinel not in after_result.text

            raw_db = db_path.read_bytes()
            secrets_found = sum(1 for s in SENTINELS if s.encode("utf-8") in raw_db)
            assert secrets_found == 0, "Contract/PII bytes found in SQLite metadata DB!"
        finally:
            _stop_uvicorn(proc2)

        summary = {
            "status": "PASS",
            "provider": args.provider,
            "workers": 1,
            "roles": [employee_summary, employer_summary],
            "restart_verification": {
                "checked_session_id": employer_summary["session_id"],
                "post_restart_result_http": after_result.status_code,
                "post_restart_status_http": after_status.status_code,
                "metadata_db_bytes": len(raw_db),
                "secrets_in_metadata_db": secrets_found,
            },
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
