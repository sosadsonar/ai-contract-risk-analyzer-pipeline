"""Offline technical checks only. These statuses cannot grant human acceptance."""

import json
from pathlib import Path

from ai_pipeline.evaluation.m10_d3_runner import EXPECTED_LOCKED_SCORER_SHA256

REQUIRED = frozenset(("M1", "M2_M2b", "M3a_M4", "M5", "M6_framework", "M7", "M8", "M9",
                      "M10_reproduction", "privacy", "OI03", "X25", "appendix_D"))


def aggregate(statuses):
    return all(statuses.get(key) == "PASS" for key in REQUIRED)


def rate(value):
    return type(value) in (float, int) and 0 <= value <= 1


def positive(value):
    return type(value) is int and value > 0


def oi03_status(path: Path, criteria: dict):
    if not path.is_file():
        return None, "NOT_EVALUATED"
    try:
        data = json.loads(path.read_bytes())
        if data["schema_version"] != "oi03_scope_precheck_report_v1":
            return None, "ERROR"
        cm = data["confusion_matrix"]
        if set(cm) != {"tp", "tn", "fp", "fn"} or not all(type(v) is int and v >= 0 for v in cm.values()):
            return None, "ERROR"
        if not isinstance(data["scope_rule_version"], str) or not data["scope_rule_version"]:
            return None, "ERROR"
        summary = {key: data[key] for key in ("scope_rule_version", "confusion_matrix", "meets_oi03_technical_gate")}
        passed = (data["full_suite_ran"] is True and data["skipped_submodule_cases"] == []
                  and data["meets_oi03_technical_gate"] is True
                  and cm["tn"] + cm["fp"] == criteria["negative_total"]
                  and cm["tp"] + cm["fn"] == criteria["positive_total"]
                  and cm["tn"] == criteria["negative_required_rejects"] and cm["fp"] == 0
                  and cm["tp"] >= criteria["positive_min_accepts"])
        return summary, "PASS" if passed else "FAIL"
    except (KeyError, ValueError, TypeError, OSError):
        return None, "ERROR"


def valid_reproduction(report):
    if not (report["schema_version"] == "d3_m10_ms3_report_v1"
            and report["evaluation_mode"] == "HANDOFF_REPRODUCTION"
            and report["held_out_opened"] is False and report["independent_gold"] is False
            and report["acceptance_eligible"] is False and report["expected_locked_scorer_sha256_match"] is True
            and report.get("locked_scorer_reference_sha256") == EXPECTED_LOCKED_SCORER_SHA256
            and report["reference_pair_labels_source"] == "PROXY_PREDICTIONS"):
        return False
    pos, neg = report["contradictory_pairs"], report["control_pairs"]
    if not (positive(pos) and positive(neg) and pos + neg == report["documents_count"]):
        return False
    for section in ("m10_brd_primary", "m10_fr32_strict_ambiguous"):
        for role in ("EMPLOYEE", "EMPLOYER"):
            for mode in ("graph_off", "graph_on"):
                row = report[section][role][mode]
                for count, total, metric in (("detected", pos, "recall"), ("false_alarms", neg, "false_alarm_rate")):
                    if type(row[count]) is not int or not rate(row[metric]) or row[metric] != row[count] / total:
                        return False
    return True


def evaluate_gates(report, oi_status):
    metrics = report["metrics"]
    dual = metrics["M3a_M4_dual_role_pipeline"]
    m2, m5, m6, m7, m8, m9, m10 = (metrics[k] for k in (
        "M2_M2b", "M5", "M6", "M7_X26", "M8", "M9", "M10_X27"
    ))
    privacy = report["privacy_inv01"]
    appendix = report["tdd_appendix_d_summary"]
    checks = {
        "M1": rate(metrics["M1"]["synthetic_f1"]) and metrics["M1"]["synthetic_f1"] == 1,
        "M2_M2b": m2["synthetic_micro_f1"] == 1 and m2["basis_type_verified"] is True
                   and m2["synthetic_basis_type_accuracy"] == 1 and m2["negative_control_passed"] is True,
        "M3a_M4": set(dual["roles"]) == {"EMPLOYEE", "EMPLOYER"}
                  and all(r["schema_errors"] == [] and r["contains_non_bmp"] is True
                          and positive(r["citations"]) and positive(r["clauses"]) for r in dual["roles"].values())
                  and all(positive(dual[k]["total"]) and dual[k]["valid"] == dual[k]["total"]
                          and dual[k]["rate"] == 1 for k in ("m3a", "m4")),
        "M5": positive(m5["total"]) and m5["hits"] == m5["total"] and m5["synthetic_recall"] == 1,
        "M6_framework": m6["framework_agreement"] == 1 and m6["framework_kappa"] == 1,
        "M7": m7["schema_version"] == "x26_d1_logo_v1" and positive(m7["logo_folds"])
              and rate(m7["macro_f1"]) and rate(m7["micro_f1"]),
        "M8": positive(m8["cases"]) and m8["cases"] == m8["input_cases"] == len(set(m8["case_ids"]))
              and m8["coverage"] == 1 and m8["fallback_case_ids"] == []
              and m8["k"] == 5 and m8["final_k"] == 8
              and rate(m8["graph_on_recall_at_5"]) and rate(m8["graph_off_recall_at_5"]),
        "M9": m9["synthetic_correct_rate"] == 1 and m9["advice_lint_detected"] is True
              and m9["unsupported_ref_sanitized"] is True,
        "M10_reproduction": m10["evidence_valid"] is True and m10["acceptance_eligible"] is False,
        "privacy": all(privacy[k] is True for k in (
            "passed", "length_preserved", "pii_removed", "fields_preserved", "provider_privacy_ok"
        )),
        "X25": report["x25_corpus_v2_draft_audit"]["all_technical_checks_passed"] is True,
        "appendix_D": positive(appendix["PASS"]) and appendix["FAIL"] == 0,
    }
    statuses = {k: "PASS" if ok else "FAIL" for k, ok in checks.items()}
    statuses["OI03"] = oi_status
    return statuses
