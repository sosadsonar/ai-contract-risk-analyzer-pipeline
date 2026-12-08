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
