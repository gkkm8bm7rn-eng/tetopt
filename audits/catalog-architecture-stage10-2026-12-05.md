# Stage 10 — isolated two-channel import rehearsal, 2026-12-05

Implemented scripts/dual-monthly-candidate.py. One external workbook and one external private rules file produce independent wholesale and designer candidate data plus private review report. No upload or deployment. The temporary review package contains internal data and is NOT a public release. The source/rules are never committed.

Verified actual December workbook in local private working environment against exact wholesale snapshot df712fbca185212af38aeb7045dc3f070b9f2e46 and designer source snapshot c5787744990d817007eb2b8eb9e733ab189d96b0. 1,302 rows. 1,197 wholesale and 1,200 designer price calculations checked independently; repeated import is idempotent. Wholesale protected records 7,668; protected changes 0. 6,751 approved gallery references agree with Git tree object IDs; snapshot mode is metadata verification only, not a local image-byte or browser test. Original index and detail variant membership, order and gallery paths preserved in both candidates.

One-time designer preparation: sync four existing display-title differences and six exact article bindings using matching workbook name/specifications, exact article and matching photobank code in both snapshots; no photo or grouping changes. Four accepted designer price patches also synchronize previously absent detail price fields. Unmatched records keep prior state.

Wholesale article 15068 is already archived and permanently blocked from reimport. Designer price review is independent: retain existing record if supplier price input is invalid. 96 provisional wholesale new executions (22 existing-card candidates, 40 grouped new-card candidates, 34 single-card candidates). No supplier photo approvals or new product publication.

Designer new-arrival priority and regression test are separately saved and validated in its isolated audit/private-december-import-2026-12-05 branch. Next gates: complete exact SKU decisions, verify supplier media, apply approved channel-specific grouping and new-item candidates, prepare public-safe projections, full source checkout media checks, browser and rollback tests. No production main changes.
