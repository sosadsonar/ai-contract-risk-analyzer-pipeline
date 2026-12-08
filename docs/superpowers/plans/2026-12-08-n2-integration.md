# N2 local integration implementation plan

Goal: finish a technically reviewable local N2 candidate from Nhat's PR47, without claiming runtime/legal/human acceptance.
Spec: user-approved five-step queue in this chat; original PROMPT_TIEP_QUAN_N2_20261208.md is the evidence map.
Baseline: 0ac46520109531a01e1e3d625fb1ed5da2925aba, main bd8e293 unchanged.

Constraints: no push/merge/messages, no new model requests/downloads/paid services, no T1/T2 or D3 runs; original Gold/RC02 immutable; 16 HOLD_RUNTIME; ND293 excluded from the Dev execution corpus; C5 incomplete, C6 open.

- [x] Task 1: materialize separate DRAFT Dev191 from Nhat's Dev192 excluding ND293, preserving reference draft/default corpus; test exclusion, checksums and fail-closed loader.
- [x] Task 2: port narrow PPE guard and masked source transport, keeping demo heuristics gated; prove two roles, free/self-purchase, independent/multi-claim warnings and masked-only source. Prior RED/GREEN belongs to earlier Dev186, not this baseline.
- [x] Task 3: carry exact-hash Gold offset sidecar, prepare conditional citation delta for BR011/015 without changing Gold or oracle; retain missing-fact HOLD.
- [x] Task 4: assemble common code/corpus/prompt/guideline/scorer pin and portable allowlisted package; review patches separately.
- [x] Task 5: record C6 revision-specific confirmations pending and a bounded C5 measurement proposal (not executed); fresh whole-branch review, targeted verification and handoff.

Review focus: no accidental demo suppression in ordinary paths; no raw text/secret in package/logs; independent claims must survive; old D1 metrics must not be attributed to changed eligibility/prompt; human/legal/freeze decisions must not be invented.

Verification: narrow pytest suites only; no model/scorer/D3 rerun. Stop an unresolved work item after three actual attempts; record setup failures separately.

Completed only in local technical/review-preparation scope. Legal applicability, live model and human approvals remain explicitly pending. Archive-boundary result is recorded in the external package receipt.
