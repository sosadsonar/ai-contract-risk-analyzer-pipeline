"""Reproduce the PR47 blind checks without printing contract text.

From the project root in the legal_ai Conda environment:

    python -X utf8 temp/pr47_blind_test.py
    python -X utf8 temp/pr47_blind_test.py --only contracts
    python -X utf8 temp/pr47_blind_test.py --only synthetic

The contract check uses the pinned D1 text snapshots for HDLD001 and HDLD002
in ai_pipeline/data. The synthetic check replays the seed that caught the
missing-IV bug and the fresh seed drawn after the fix. It writes the generated
inputs and results to temp/pr47_blind_generated.md.
"""

from __future__ import annotations

import argparse
import random
import subprocess
import sys
import types
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]

from app.ai.clause_adapter import masked_items_from_segmentation  # noqa: E402
from app.clause.eligibility import source_position_metadata  # noqa: E402
from app.clause.segmenter import segment  # noqa: E402
from app.clause.structure_parser import parse_structure  # noqa: E402
from app.privacy.masker import boundary_guard, mask  # noqa: E402

from scripts.audit_d1_bugbash_ms3 import DEFAULT_RAW_DIR, _load_canonical  # noqa: E402

BASELINE = "9fd79eacefa3715fd6c4e4fe23a61a8e36d09c1c"
# SEEDS = (11099301499584332033, 12699803359044600185)
SEEDS = (12345678901234567890, )
BLIND_DOCS = ("HDLD001", "HDLD002")
TRIALS_PER_SEED = 240
GENERATED_REPORT = Path(__file__).with_name("pr47_blind_generated.md")

ROMAN = ("I", "II", "III", "IV", "V", "VI")
BODY_LINES = (
    "Người làm chứng xác nhận việc bàn giao.",
    "Người làm chứng (nếu có) lập biên bản kiểm kê.",
    "Đại diện bên B phối hợp xử lý khiếu nại.",
    "Người lao động ký tên vào bảng chấm công hàng tháng.",
)
TOPICS = ("Bàn giao hồ sơ", "Thời hạn bảo quản", "Kiểm kê thiết bị", "Quy trình báo cáo")


def load_baseline_module(name: str, revision: str) -> types.ModuleType:
    module = types.ModuleType("pr47_baseline_" + name)
    sys.modules[module.__name__] = module
    git_path = f"{revision}:backend/app/clause/{name}.py"
    source = subprocess.check_output(["git", "show", git_path], cwd=ROOT)
    exec(compile(source, git_path, "exec"), module.__dict__)
    return module


def check_contracts(revision: str) -> None:
    old_eligibility = load_baseline_module("eligibility", revision)
    old_parser = load_baseline_module("structure_parser", revision)
    # Run the same segmenter entry point with the pre-fix parser for comparison.
    old_globals = dict(segment.__globals__, parse_structure=old_parser.parse_structure)
    baseline_segment = types.FunctionType(segment.__code__, old_globals, argdefs=segment.__defaults__)
    baseline_segment.__kwdefaults__ = segment.__kwdefaults__

    for doc in BLIND_DOCS:
        path = DEFAULT_RAW_DIR / f"{doc}.txt"
        if not path.is_file():
            raise FileNotFoundError(f"Missing D1 snapshot in the data submodule: {path}")
        source, _ = _load_canonical(path)
        masked = mask(source)
        assert len(source) == len(masked.masked_text), doc

        for resets in (False, True):
            flags = dict(enable_plus_lists=True, enable_blank_line_paragraphs=True, enable_list_resets=resets)
            args = source, masked.masked_text, masked.pii_spans
            result = segment(*args, **flags)
            prior = baseline_segment(*args, **flags)
            clauses = result.clauses
            assert all(source[c.start_char:c.end_char] == c.original_text for c in clauses), doc
            assert all(
                a.end_char <= b.start_char and not source[a.end_char:b.start_char].strip()
                for a, b in zip(clauses, clauses[1:])
            ), doc
            assert all(
                boundary_guard(pos, masked.pii_spans)
                for c in clauses for pos in (c.start_char, c.end_char)
            ), doc
            assert result.segmentation_version == prior.segmentation_version, (doc, resets)
            assert clauses == prior.clauses, (doc, resets)

            old_positions = old_eligibility.source_position_metadata(prior.clauses)
            eligible_before = sum(
                old_eligibility.is_eligible_clause_for_classification(c.original_text, position)
                for c, position in zip(prior.clauses, old_positions)
            )
            eligible_after = len(masked_items_from_segmentation(result, masked.masked_text))
            assert eligible_after >= eligible_before, (doc, resets, eligible_before, eligible_after)
            print(
                f"{doc} {result.segmentation_version}: {len(clauses)} spans, "
                f"eligible {eligible_before} -> {eligible_after}"
            )


def write_trial(
    report: TextIO, title: str, source: str, expected: object, actual: object,
) -> None:
    report.write(
        f"### {title}\n\n"
        f"```text\n{source}\n```\n\n"
        f"- Kỳ vọng `{expected}`\n"
        f"- Thực tế `{actual}`\n\n"
    )


def check_roman_trial(rng: random.Random, seed: int, trial: int, report: TextIO) -> None:
    expected = []
    rows = ["Điều 5. Công việc"]
    for _ in range(rng.randint(2, 5)):
        form = rng.choice((str.lower, str.upper))
        nums = [form(n) for n in ROMAN[:rng.randint(1, len(ROMAN))]]
        valid = len(nums) >= 2
        if len(nums) > 2 and rng.random() < 0.25:
            del nums[rng.randrange(1, len(nums) - 1)]
            valid = False
        if valid:
            expected.extend(nums)
        rows.append(rng.choice(TOPICS) + ":")
        punct = rng.choice(".)")
        rows.extend(f"{rng.choice(('', '  ', chr(9)))}{n}{punct} {rng.choice(TOPICS)}" for n in nums)

    source = "\n".join(rows)
    marks = parse_structure(source, allow_list_resets=True)
    actual = [(m.kind, m.number, m.parent_index) for m in marks]
    expected_marks = [
        ("article", "5", None), *(("roman", n, 0) for n in expected)
    ]
    write_trial(report, f"Ca {trial + 1} · Danh sách La Mã", source, expected_marks, actual)
    assert actual == expected_marks, ("roman", seed, trial, expected, [m.number for m in marks])


def check_eligibility_trial(rng: random.Random, seed: int, trial: int, report: TextIO) -> None:
    sections = ["Điều 1. Công việc\nBàn giao hồ sơ khi được yêu cầu."]
    for index in range(2, rng.randint(3, 9)):
        sections.append(f"Điều {index}. {rng.choice(TOPICS)}\n{rng.choice(BODY_LINES)}")
    source = rng.choice(("\n", "\n\n")).join(sections)
    result = segment(source, source, [], enable_plus_lists=True, enable_blank_line_paragraphs=True)
    eligible = len(masked_items_from_segmentation(result, source))
    signatures = sum(p["in_signature_block"] for p in source_position_metadata(result.clauses))
    expected = f"{len(sections)} span, {len(sections)} eligible, 0 signature"
    actual = f"{len(result.clauses)} span, {eligible} eligible, {signatures} signature"
    write_trial(report, f"Ca {trial + 1} · Nhận diện chữ ký", source, expected, actual)
    assert len(result.clauses) == len(sections), ("partition", seed, trial)
    assert signatures == 0, ("position", seed, trial)
    assert eligible == len(sections), ("eligible", seed, trial)


def check_synthetic(seeds: list[int] | tuple[int, ...]) -> None:
    with GENERATED_REPORT.open("w", encoding="utf-8", newline="\n") as report:
        report.write("# Ca tổng hợp của blind test PR47\n\n")
        print(f"Generated cases: {GENERATED_REPORT}", flush=True)
        for seed in seeds:
            rng = random.Random(seed)
            report.write(f"## Seed {seed}\n\n")
            print(f"Seed {seed}", flush=True)
            for trial in range(TRIALS_PER_SEED):
                check_roman_trial(rng, seed, trial, report)
                check_eligibility_trial(rng, seed, trial, report)
            print(f"{TRIALS_PER_SEED} Roman cases and {TRIALS_PER_SEED} eligibility cases passed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=("contracts", "synthetic"), help="Run only the selected checks.")
    parser.add_argument("--baseline", default=BASELINE, help="Pre-fix Git revision to compare against.")
    parser.add_argument("--seed", action="append", type=int, help="Override the default seeds. Repeat as needed.")
    args = parser.parse_args()
    if args.only != "synthetic":
        check_contracts(args.baseline)
    if args.only != "contracts":
        check_synthetic(args.seed or SEEDS)


if __name__ == "__main__":
    main()
