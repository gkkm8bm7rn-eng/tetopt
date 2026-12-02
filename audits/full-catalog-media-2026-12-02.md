# Full catalog media review — 2026-12-02
Baseline: 08db26910427ca130f3cc773f60a0d8079353f94. Scope: every active model and variant, including accessories. No production publication from this branch.
- 613 models; 1,466 variants; 7,450 gallery references.
- Four physically inspected replacement covers (Dover 970, Spark 1266, Fluffy 1005, Eton-Low 1002). Existing images retained and reordered; index and detail agree.
- Aviator 1212: current three gallery views do not show the front. Search unused local assets then supplier's exact article; do not substitute another finish.
- All remaining covers and ALL galleries are pending actual visual review. Existing verification flags do not count.
- First frame: entire exact product, front three-quarter for seating; complete informative view for tables, cabinets, sets, beds and other goods. Close-ups and drawings are supplementary only. Do not generate or borrow from other variants. If no full view, search exact article photobank again, then mark unresolved.
- Review every existing and unlisted local file; verify model/finish/structure; record approved cover and Git blob hash, review all gallery frames; preserve original assets and useful technical drawings. No automatic approvals by filename.
- Run `python scripts/audit-catalog-media.py --html /tmp/tetopt-media-review` for batches. The release gate `python scripts/audit-catalog-media.py --gate` intentionally fails until all active variants and galleries are approved. This is a standalone gate, not yet integrated into deployment.
- Before release: rebase onto current main, rerun checks, compare non-media data semantically, ensure carousel starts with explicit approved cover, rebuild versioned shell if runtime changed, test mobile, color variants, cart, favorites, prices, filter, detail and rollback. Publish atomically only after pass.
