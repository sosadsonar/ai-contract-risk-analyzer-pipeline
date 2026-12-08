# Legal Corpus v2 RC1 Draft (`legal_corpus_2026-12-08_n2_v2_rc1_draft`)

- **Status:** `DRAFT` (`release_status: DRAFT` — fail-closed unless `allow_draft=True`).
- **Rollback Pin Preserved:** `data/legal_corpus/` (`legal_corpus_2026-11-14_v02`, `APPROVED`, 16 provisions, 5 edges) is intentionally kept untouched per `docs/CORPUS_V2_RELEASE_GATE_2026-11-15.md` until 1 independent reviewer (N1 or N3) completes `X-25` sign-off and produces `review_receipts.json`.
- **Contents:** 192 provisions, 71 manual verified edges (`REFERS_TO` / `GUIDES`), 12 clause labels in `label_map.yaml`.

## Summary of Changes from Dev186
1. **X-24 Structure:**
   - `BLLD2019:art130` reduced to heading-only and removed from `label_map.yaml` (clause texts remain in `art130:cl1` and `art130:cl2`).
   - `BLLD2019:art124` reduced to heading-only, removed from `label_map.yaml`, and split into `BLLD2019:art124:cl1`..`cl4` (weight `0.98` under `EMPLOYEE_OBLIGATIONS_DISCIPLINE`).
2. **Article 126 Reference Closure:**
   - Added verbatim `BLLD2019:art126` from `https://phapluat.gov.vn/legal-documents/139264?tabName=noidung`.
   - Added `MANUAL` `REFERS_TO` edge `BLLD2019:art125:cl3 -> BLLD2019:art126`.
3. **Decree 293/2025/NĐ-CP (`X-29`):**
   - Added verbatim `ND293_2025:art3:cl1` from `https://phapluat.gov.vn/legal-documents/183939?tabName=noidung` (`effective_from: 2026-01-01`, Region IV: `3.700.000` VND/month, `17.800` VND/hour) with `COMPENSATION_BENEFITS: 0.85`.
4. **Metadata Uniformity:**
   - Standardized `(document_name, version)` uniformly per `document_id` across all 192 provisions while preserving per-provision `effective_from` dates.
5. **Preserved Gates:**
   - Existing `label_map.yaml` weights unchanged (avoiding overfitting on 4 D1 contracts; awaiting `OI-10` freeze with N1/N3).
   - `BR-011` (`BLLD2019:art29:cl1..cl2`) and `BR-015` (`BLLD2019:art36:cl1`) kept `HOLD`.

See `X25_REVIEWER_CHECKLIST.md` for independent reviewer sign-off steps.
