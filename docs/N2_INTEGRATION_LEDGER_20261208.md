# SDD ledger — plan: docs/superpowers/plans/2026-12-08-n2-integration.md

Baseline 0ac4652; initial worktree clean; citation/demo/taxonomy baseline 37 tests passed, 0 model calls.
Pre-flight: Task1 produces separate Dev191 for Task2/4; Task3 produces review-only sidecars consumed by Task4, not runtime mapping. Task4 pins exact revision for Task5, not signatures.
Ruling: use PR47 cumulative source, preserving remote draft192/reference and default approved16 — imports only the N2-relevant upstream work, not PR48/49 D3/UI tasks. Cost: PR48/49 require separate integration review later.
Ruling: create a separate Dev191 excluding ND293 instead of editing upstream draft192 — honors the runtime boundary while retaining Nhat's evidence. Cost: different manifest must be pinned and reviewed.
Model request budget: 0. No independent scorer rerun; Nhat's deliverables received.

Task 1: complete — Dev191 excludes ND293, 71 edges; reference draft192 and approved16 unchanged semantically; RED absent destination -> GREEN 2 corpus tests. Added LF attributes for hashed draft/review corpus bytes.
Task 2: complete — ported PPE guard + masked-only source path; legacy demo gates preserved. RED 7 source-path failures -> GREEN 13 new scoped tests; related regression 192/192 passed. No model calls.
Ruling: retain exact measured prompt f1446409 and prior opt-in Graph/Dev/citation patches, while preserving Nhat eligibility/parser/scope fixes — avoids silently losing earlier work. Cost: this combined candidate still has no new end-to-end model measurement.
Task 3: complete in review-only scope — Art29 proposal copied with hashes verified; BR011 applicability UNKNOWN, BR015 no justified concrete point; both HOLD. Exact-offset sidecar preserved separately, Gold/oracle untouched.
Task 5 preparation: C5 at most 2-request subset proposal not executed; common-pin C6 packet has no human signatures and is independent of C5. Upstream acting-as-N2 wording corrected for this candidate.

Final review: fresh independent AI reviewer examined ed80670 against 0ac4652; no human/legal review claimed. Found PPE multi-fact downgrade, D1 excerpt in guideline, expandable payload, cross-checkout byte pin and missing Data guideline provenance. Minor integrity/source-binding/header issues were also addressed within the same boundary fixes.
Final: fixed findings — 9 dedicated regressions observed RED then GREEN; 26 scoped checks passed, full authorized related suite 201/201; lint and git diff --check PASS. No second review claimed. No deferred technical minors remain.
Task 4: complete in local preparation scope — exact file allowlist, canonical LF for source, exact evidence bytes, current Data guideline review/provenance and pin-ready package. Clean extraction and LF Git boundary results are recorded externally with the final archive hash.
Task 5: complete in preparation scope — no signatures created; C6 common-pin packet OPEN independently of incomplete C5; subset proposal not executed. Branch/worktree retained under the user's no-push/no-merge instruction.
Ruling: use a sanitized derived annotation guideline in the portable common pin and retain exact source revision/path/hash separately — removes a D1 excerpt while preserving policy and provenance. Cost: independent source comparison still refers to the original Data revision.
Ruling: verify the authorized related suites, not unrelated broad/model/D3 tests — user explicitly limited reruns. Cost: no claim that all repository or CI/live checks passed.
