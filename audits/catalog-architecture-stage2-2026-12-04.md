# Architecture migration — stage 2: exact structural decisions

No live data changed. For deliberate new items, grouping, photos or article
bindings, prepare a candidate in a separate branch using the existing review
tools. The new transition checker compares it to the full production base.

1. Run `python3 scripts/check-catalog-transition.py BASE --propose` and save
   the unsigned output outside the checkout for review. The draft includes
   exact old/new SHA-256 values for every protected record changed. Inspect
   the actual diff as well; hashes are not a substitute for review.
2. Obtain an explicit owner decision for the actual scope. Only then fill
   reason and ownerDecisionRef with the real decision reference, and save
   the exact draft as `audits/structural-transitions/BASE.json` in the
   candidate branch. No blanket approvals; no invented decision references.
3. Re-run the gate, history check, importer and browser tests. If the base
   moves or candidate changes, generate a fresh decision; stale, incomplete,
   surplus or reused plans are rejected. Historical decisions are immutable.
4. Approval metadata is an audit reference, not cryptographic proof of user
   authorization. A human reviewer must verify it and enforce merge policy.
   GitHub main protection was reported disabled; connector has no
   administrative ruleset write tool. Until owner enables branch protection,
   direct writes can bypass CI. No claim of absolute enforcement.

Commercial imports additionally compare their candidate in memory against
the on-disk protected structure before any writes. Existing visual gate,
article checks and approval history remain independently required.
