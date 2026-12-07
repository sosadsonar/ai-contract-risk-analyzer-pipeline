#!/usr/bin/env python3
"""Portable 12-fixture test suite & budget auditor for DataGraph caps and stopping rules."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_corpus(fx: dict, provisions_override: list[dict] | None = None, edges_override: list[dict] | None = None):
    from app.legal.corpus_loader import LegalCorpus, LegalEdge, LegalProvision

    provs = []
    for raw in (provisions_override if provisions_override is not None else fx["provisions"]):
        provs.append(
            LegalProvision(
                citation_id=raw["citation_id"],
                document_id=raw["document_id"],
                document_name=raw["document_name"],
                article=raw["article"],
                clause=raw["clause"],
                point=raw["point"],
                parent_path=tuple(raw["parent_path"]),
                content=raw["content"],
                version=raw["version"],
                effective_from=date.fromisoformat(raw["effective_from"]),
                effective_to=date.fromisoformat(raw["effective_to"]) if raw["effective_to"] else None,
            )
        )
    edges = tuple(
        LegalEdge(
            from_citation_id=e["from_citation_id"],
            to_citation_id=e["to_citation_id"],
            edge_type=e["edge_type"],
            origin=e["origin"],
        )
        for e in (edges_override if edges_override is not None else fx["edges"])
    )
    return LegalCorpus(
        corpus_version="synthetic_fixture_v1",
        graph_version="synthetic_graph_v1",
        timezone="Asia/Ho_Chi_Minh",
        release_status="DRAFT",
        provisions=tuple(provs),
        edges=edges,
        label_map=fx["label_map"],
    )


def run_fixtures(root: Path, emit_audit_csv: bool = False) -> tuple[bool, list[str], list[dict]]:
    sys.path.insert(0, str(root / "backend"))
    from app.domain.errors import LegalCorpusConflict
    from app.legal.baseline_retriever import BaselineRetriever
    from app.legal.corpus_loader import LegalCorpus, LegalEdge, LegalProvision
    from app.legal.corpus_validator import validate_corpus
    from app.legal.data_graph import DataGraph, get_candidates

    fixtures_path = root / "FIXTURES_NEW_12.json"
    doc = json.loads(fixtures_path.read_text(encoding="utf-8"))
    fixtures = doc["fixtures"]
    assert len(fixtures) == 12, f"Expected 12 fixtures, found {len(fixtures)}"

    log_lines: list[str] = []
    audit_rows: list[dict] = []
    all_passed = True

    for fx in fixtures:
        fid = fx["fixture_id"]
        inv = fx["expected_invariants"]
        as_of = date.fromisoformat(fx["as_of"])
        cfg = SimpleNamespace(**fx["cfg"])
        corpus = build_corpus(fx)
        ret = BaselineRetriever(corpus, final_k=cfg.RETRIEVAL_FINAL_K, seed_k=3, allow_draft=True)
        graph = DataGraph(corpus, allow_draft=True)

        t0 = time.perf_counter()
        failures: list[str] = []
        audit_dict: dict = {}

        base = ret.retrieve(fx["query_text"], fx["query_labels"], as_of=as_of)
        seed_ids = {s.citation_id for s in base.seeds}
        pool_ids = {p.citation_id for p in base.baseline_pool}

        mode = fx["caller_mode"]
        fallback = False
        entries = ()

        try:
            if mode == "legacy_expand_without_query_text":
                # Must work WITHOUT passing query_text AND WITHOUT GRAPH_MAX_STEM_* on cfg
                entries = graph.expand(base.seeds, base.baseline_pool, cfg, as_of=as_of)
                entries_gc, fallback = get_candidates(ret, graph, fx["query_text"], fx["query_labels"], as_of, cfg)
                assert len(entries_gc) <= cfg.RETRIEVAL_FINAL_K
                try:
                    entries_chk = graph.expand(base.seeds, base.baseline_pool, cfg, as_of=as_of, audit=audit_dict)
                    assert [e.citation_id for e in entries_chk] == [e.citation_id for e in entries]
                except TypeError:
                    pass
            elif mode == "dirty_duplicate_expand":
                dirty_seeds = (base.seeds[0], base.seeds[0])
                dup_pool = list(base.baseline_pool) + [base.baseline_pool[1]]
                try:
                    entries = graph.expand(dirty_seeds, dup_pool, cfg, as_of=as_of, query_text=fx["query_text"], audit=audit_dict)
                except TypeError:
                    entries = graph.expand(dirty_seeds, dup_pool, cfg, as_of=as_of, query_text=fx["query_text"])
            else:
                try:
                    # Direct call when inspectable audit is supported; also verify get_candidates matches
                    entries_gc, fallback = get_candidates(ret, graph, fx["query_text"], fx["query_labels"], as_of, cfg)
                    entries_exp = graph.expand(base.seeds, base.baseline_pool, cfg, as_of=as_of, query_text=fx["query_text"], audit=audit_dict)
                    assert [e.citation_id for e in entries_gc] == [e.citation_id for e in entries_exp]
                    entries = entries_exp
                except TypeError:
                    entries, fallback = get_candidates(ret, graph, fx["query_text"], fx["query_labels"], as_of, cfg)
        except Exception as exc:
            failures.append(f"unexpected_exception: {type(exc).__name__}: {exc}")

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        result_ids = [e.citation_id for e in entries]
        result_set = set(result_ids)

        # Count stem children added outside baseline_pool (and use audit_dict when supported)
        stem_ids_in_corpus = {
            p["citation_id"]
            for p in fx["provisions"]
            if p["content"].rstrip().endswith(":")
        }
        direct_ref_ids = {
            e["to_citation_id"] if e["from_citation_id"] in seed_ids else e["from_citation_id"]
            for e in fx["edges"]
            if e["edge_type"] == "REFERS_TO" and (e["from_citation_id"] in seed_ids or e["to_citation_id"] in seed_ids)
        } - seed_ids
        added_children_by_stem: dict[str, list[str]] = {}
        for item in entries:
            cid = item.citation_id
            if cid in seed_ids or cid in direct_ref_ids or cid in pool_ids:
                continue
            parent_id = ":".join(cid.split(":")[:-1])
            if parent_id in stem_ids_in_corpus and parent_id in direct_ref_ids:
                added_children_by_stem.setdefault(parent_id, []).append(cid)

        # Standard invariants
        if len(result_ids) > inv["max_final_k"]:
            failures.append(f"top_k_exceeded: len={len(result_ids)} > {inv['max_final_k']}")
        if inv.get("unique_ids") and len(result_ids) != len(result_set):
            failures.append(f"duplicate_ids_in_result: {result_ids}")
        if "fallback" in inv and fallback != inv["fallback"]:
            failures.append(f"fallback_mismatch: got={fallback} expected={inv['fallback']}")
        for bad_id in inv.get("forbidden_ids", []):
            if bad_id in result_set:
                failures.append(f"forbidden_id_present: {bad_id}")
        for req_id in inv.get("required_all_in_result", []):
            if req_id not in result_set:
                failures.append(f"required_id_missing: {req_id} not in {result_ids}")

        # Cap check per stem
        max_stem_cap = inv["max_stem_children_per_stem"]
        for st_id, kids in added_children_by_stem.items():
            if len(kids) > max_stem_cap:
                failures.append(f"stem_child_cap_exceeded: {st_id} added {len(kids)} > {max_stem_cap} ({kids})")
        if audit_dict:
            for st_id, cnt in audit_dict.get("per_stem_added", {}).items():
                if cnt > max_stem_cap:
                    failures.append(f"audit_stem_child_cap_exceeded: {st_id}={cnt} > {max_stem_cap}")
            if audit_dict.get("depth_reached", 0) > inv.get("max_depth", 2):
                failures.append(f"depth_exceeded: {audit_dict.get('depth_reached')} > {inv.get('max_depth', 2)}")
            if "max_unique_stems_unfolded" in inv and audit_dict.get("stems_unfolded", 0) > inv["max_unique_stems_unfolded"]:
                failures.append(f"stems_unfolded_exceeded: {audit_dict.get('stems_unfolded')} > {inv['max_unique_stems_unfolded']}")
            if "max_stem_children_per_query" in inv and audit_dict.get("stem_children_added", 0) > inv["max_stem_children_per_query"]:
                failures.append(f"query_stem_cap_exceeded: {audit_dict.get('stem_children_added')} > {inv['max_stem_children_per_query']}")
        else:
            if fid == "FIX_02_MULTI_SEED_SAME_STEM" and len(added_children_by_stem.get("SYN:art2:cl1", [])) > inv["max_stem_children_per_stem"]:
                failures.append("pre_patch_multi_seed_same_stem_cap_exceeded")

        # Mode-specific assertions
        if mode == "cycle_and_self_loop_check":
            # Direct corpus with explicit self-loop edge must fail validate_corpus cleanly
            bad_corpus = build_corpus(fx, edges_override=fx["edges"] + [{"from_citation_id": "SYN:art2:cl1", "to_citation_id": "SYN:art2:cl1", "edge_type": "REFERS_TO", "origin": "MANUAL"}])
            try:
                validate_corpus(bad_corpus)
                failures.append("self_loop_edge_was_not_rejected_by_validate_corpus")
            except LegalCorpusConflict:
                pass
            # Defensive adjacency check: even if _adjacency contains a self-loop PARENT_OF on stem, expand must ignore it
            from app.legal.data_graph import GraphNeighbor
            adj_copy = dict(graph._adjacency)
            adj_copy["SYN:art2:cl1"] = tuple(list(adj_copy.get("SYN:art2:cl1", ())) + [GraphNeighbor("SYN:art2:cl1", "PARENT_OF", "AUTO", "FORWARD")])
            graph._adjacency = adj_copy
            try:
                res_sl = graph.expand(base.seeds, base.baseline_pool, cfg, as_of=as_of, query_text=fx["query_text"])
                if len([x for x in res_sl if x.citation_id == "SYN:art2:cl1"]) > 1:
                    failures.append("self_loop_duplicated_stem")
            except Exception as exc:
                failures.append(f"injected_self_loop_crashed: {exc}")

        elif mode == "tie_break_order_invariance":
            rev_corpus = build_corpus(fx, provisions_override=list(reversed(fx["provisions"])), edges_override=list(reversed(fx["edges"])))
            rev_ret = BaselineRetriever(rev_corpus, final_k=cfg.RETRIEVAL_FINAL_K, seed_k=3, allow_draft=True)
            rev_graph = DataGraph(rev_corpus, allow_draft=True)
            rev_entries, rev_fb = get_candidates(rev_ret, rev_graph, fx["query_text"], fx["query_labels"], as_of, cfg)
            if [x.citation_id for x in rev_entries] != result_ids or rev_fb:
                failures.append(f"tie_break_changed_under_reverse_order: {result_ids} vs {[x.citation_id for x in rev_entries]}")

        elif mode == "fallback_and_multi_stem_matrix":
            dis_cfg = SimpleNamespace(**{**fx["cfg"], "DATA_GRAPH_ENABLED": False})
            dis_entries, dis_fb = get_candidates(ret, graph, fx["query_text"], fx["query_labels"], as_of, dis_cfg)
            if dis_fb or [x.citation_id for x in dis_entries] != [x.citation_id for x in base.baseline_pool]:
                failures.append("disabled_graph_fallback_mismatch")
            none_entries, none_fb = get_candidates(ret, None, fx["query_text"], fx["query_labels"], as_of, cfg)
            if none_fb or [x.citation_id for x in none_entries] != [x.citation_id for x in base.baseline_pool]:
                failures.append("none_graph_fallback_mismatch")
            bad_cap_cfg = SimpleNamespace(**{**fx["cfg"], "GRAPH_MAX_CHILDREN_PER_SEED": 0})
            fb_entries, fb_flag = get_candidates(ret, graph, fx["query_text"], fx["query_labels"], as_of, bad_cap_cfg)
            if not fb_flag or [x.citation_id for x in fb_entries] != [x.citation_id for x in base.baseline_pool]:
                failures.append("invalid_cap_did_not_trigger_fallback_true")
            # Ambiguous active version error must also trigger clean fallback=True
            ambig_corpus = LegalCorpus(
                corpus_version="amb", graph_version="amb", timezone="Asia/Ho_Chi_Minh", release_status="DRAFT",
                provisions=(
                    corpus.provisions[0],
                    LegalProvision("SYN:art2:cl1", "SYN", "Doc", "2", "1", None, ("SYN", "art2", "cl1"), "1. Stem:", "v1", date(2020, 1, 1), None),
                    *corpus.provisions[2:],
                ),
                edges=corpus.edges,
                label_map=corpus.label_map,
            )
            bad_graph = DataGraph.__new__(DataGraph)
            bad_graph._versions = {"SYN:art1:cl1": [corpus.provisions[0]], "SYN:art2:cl1": [corpus.provisions[1], corpus.provisions[1]]}
            bad_graph._adjacency = graph._adjacency
            bad_graph._idf_cache = {}
            amb_entries, amb_fb = get_candidates(ret, bad_graph, fx["query_text"], fx["query_labels"], as_of, cfg)
            if not amb_fb or [x.citation_id for x in amb_entries] != [x.citation_id for x in base.baseline_pool]:
                failures.append("ambiguous_version_did_not_trigger_fallback_true")

        # Assert contract metadata required by CAP_CONTRACT in patched runs
        if not audit_dict and fid in {"FIX_01_STEM_OVER_CHILD_CAP", "FIX_02_MULTI_SEED_SAME_STEM", "FIX_12_FALLBACK_AND_MULTI_STEM_CAP"}:
            failures.append("missing_audit_telemetry_in_expand")

        status = "PASS" if not failures else "FAIL"
        if status == "FAIL":
            all_passed = False
        log_lines.append(
            f"[{status}] {fid} ({fx['category']}): len={len(result_ids)} fallback={fallback} "
            f"added_by_stem={ {k: len(v) for k, v in added_children_by_stem.items()} } "
            f"audit={audit_dict or 'UNSUPPORTED'} elapsed_ms={elapsed_ms:.2f} failures={failures}"
        )
        audit_rows.append({
            "suite": "SYNTHETIC_12",
            "case_or_fixture_id": fid,
            "role": "SYNTHETIC",
            "seeds_count": len(base.seeds),
            "depth_reached": audit_dict.get("depth_reached", "N/A"),
            "neighbors_examined": audit_dict.get("neighbors_examined", "N/A"),
            "neighbors_accepted": audit_dict.get("neighbors_accepted", "N/A"),
            "direct_children_accepted": audit_dict.get("direct_children_accepted", "N/A"),
            "stems_discovered": audit_dict.get("stems_discovered", "N/A"),
            "stems_unfolded": audit_dict.get("stems_unfolded", "N/A"),
            "stem_children_examined": audit_dict.get("stem_children_examined", "N/A"),
            "stem_children_added": audit_dict.get("stem_children_added", sum(len(v) for v in added_children_by_stem.values())),
            "per_stem_added": json.dumps(audit_dict.get("per_stem_added", {k: len(v) for k, v in added_children_by_stem.items()}), ensure_ascii=False),
            "dedupe_skipped": audit_dict.get("dedupe_skipped", "N/A"),
            "ops_count": audit_dict.get("ops_count", "N/A"),
            "elapsed_ms": f"{elapsed_ms:.3f}",
            "final_len": len(result_ids),
            "status": status,
        })

    if emit_audit_csv:
        with open(root / "GRAPH_BUDGET_AUDIT.csv", "w", encoding="utf-8", newline="\n") as f:
            cols = list(audit_rows[0].keys())
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(audit_rows)

    return all_passed, log_lines, audit_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 12 synthetic Graph cap fixtures.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--emit-audit", action="store_true")
    args = parser.parse_args()
    ok, lines, _ = run_fixtures(args.root.resolve(), emit_audit_csv=args.emit_audit)
    for ln in lines:
        print(ln)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
