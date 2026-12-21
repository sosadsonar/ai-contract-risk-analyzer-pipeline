"""Offline Dev lookup for one confirmed place of employer activity. No address inference."""

import argparse
import json
import re
from datetime import date
from hashlib import sha256
from pathlib import Path

from app.risk.local_bounds import norm
from app.risk.regional import declared_region, regional_rates


def resolve(annex, catalog, day, province, unit, *, unchanged=False, special_case=False):
    """Return statutory table cells, never an individual entitlement or a compliance verdict."""
    if special_case or day < date(2026, 1, 1) or day >= date(2028, 1, 1):
        return {"status": "manual_review"}
    doc = "ND293_2025" if day.year == 2026 else "ND399_2026"
    ids = [f"{doc}:art3:cl{i}" for i in range(1, 4)]
    if doc not in annex or any(
        k not in catalog or catalog[k].effective_from > day or (catalog[k].effective_to and catalog[k].effective_to < day)
        for k in ids
    ):
        return {"status": "incomplete_source"}
    data = annex[doc]
    item = data["places"].get(norm(province), {}).get(norm(unit))
    if not item or item["mode"] == "hold":
        return {"status": "unresolved"}
    row = data["rows"][item["row"]]
    if item["mode"] == "remaining" and unchanged is not True:
        return {"status": "verify_unit", "code": item["code"]}
    rates = regional_rates(ids, catalog)
    if item["mode"] not in {"named", "remaining"} or row["zone"].lower() not in rates:
        return {"status": "incomplete_source"}
    month, hour = rates[row["zone"].lower()]
    return dict(status="table_only", as_of=day.isoformat(), mode=item["mode"], code=item["code"],
                ids=ids, appendix=row, month=month, hour=hour,
                review=["Nơi hoạt động, chi nhánh, khu nhiều vùng, đổi tên, chia hoặc lập mới",
                        "Điều kiện áp dụng tại Điều 4 và quyền lợi được bảo lưu tại Điều 5"])


def check_declaration(lookup, result, version):
    """Compare only an explicit wage region with a separately confirmed workplace."""
    if lookup["status"] != "table_only":
        return []
    if lookup["as_of"] != result.get("analysis_date") or result.get("version_pins", {}).get("corpus_version") != version:
        raise ValueError("incompatible result")
    rows = []
    for clause in result["clauses"]:
        region = declared_region(clause["original_text"])
        if region:
            cid = clause["clause_id"]
            if not re.fullmatch(r"cl_\d+", cid):
                raise ValueError("invalid clause identifier")
            status = "same_region" if region == lookup["appendix"]["zone"] else "region_mismatch"
            rows.append(dict(clause_id=cid, declared=region, status=status))
    return rows


def annex_matches(payload, manifest: bytes) -> bool:
    # Verified successors preserve both wage decrees and the pinned annex.
    digest = sha256(manifest).hexdigest()
    return digest in payload["manifests"] or digest in {
        "7f35bf1abea3119febca68b7095404dd7f7408d36f8c2c868529ebec0050e618",
        "d5a33f3ed87172b9082bd1415e5b7cb8340b510d334d1c75214bcbb36a78747d",
        "1d1918be2083b11912fe60ba33dc3e7daf3a03f4f54e099dd32342f0affd84ad",
    }


def main():
    from app.legal.corpus_loader import load_corpus

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("annex", type=Path)
    parser.add_argument("day", type=date.fromisoformat)
    parser.add_argument("province")
    parser.add_argument("unit")
    parser.add_argument("--unchanged", action="store_true", help="Confirmed unchanged unit from the 2025 register")
    parser.add_argument("--special-case", action="store_true", help="Require manual review")
    parser.add_argument("--result", type=Path, help="Compare declared pay region in a local JSON result for the same date and corpus")
    args = parser.parse_args()
    raw = args.annex.read_bytes()
    if sha256(raw).hexdigest() != ANNEX_SHA256:
        parser.error("unverified annex")
    payload = json.loads(raw)
    manifest = (args.corpus / "manifest.yaml").read_bytes()
    if not annex_matches(payload, manifest):
        parser.error("unsupported corpus")
    corpus = load_corpus(args.corpus, allow_draft=True)
    catalog = {p.citation_id: p for p in corpus.provisions}
    result = resolve(payload["documents"], catalog, args.day, args.province, args.unit,
                     unchanged=args.unchanged, special_case=args.special_case)
    if args.result:
        try:
            result["comparisons"] = check_declaration(result, json.loads(args.result.read_bytes()), corpus.corpus_version)
        except (ValueError, TypeError, KeyError, AttributeError, OSError):
            parser.error("invalid or incompatible result")
    print(json.dumps(result, ensure_ascii=False))


ANNEX_SHA256 = "bb302a6b3874ac2a5f7ea4a3f72406693a4d8fa664e351110342d37bb430ed7b"


if __name__ == "__main__":
    main()
