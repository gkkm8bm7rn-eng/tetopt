# Architecture migration — stage 1: freeze published decisions

Reference production commit: 1d4f29b46afee1e5be03f8e84fba6c8aa2f33ae0. Branch: audit/catalog-architecture-2026-12-04.
No storefront, catalog, assets, prices, policy or review-ledger edits in this stage.

- All existing model IDs, model order, variant membership/order, index/detail
  fields, categories, policy, legacy structure, galleries and identity fields
  are compared against the pre-change Git commit.
- Only wholesalePrice, retailPrice, availability, isNew and the three already
  supported logistics attributes may change in a commercial import.
- Any other difference fails closed. A later stage must implement explicit
  reviewed structural transitions (new items, grouping, article completion,
  gallery approvals). There is deliberately no general bypass in this stage.
- Existing media gate verifies image bytes and review history independently.
- CI additionally exercises the real importer in a temporary checkout.
- GitHub branch protection / required checks must be verified before promotion:
  CI failure alone is not a guarantee against a direct push or admin override.
- Do not use catalog.json as authoritative data. It remains unchanged for
  compatibility. Full canonical compilation and isolated designer export
  are subsequent stages; no designer repository changes.
- Revert the migration commit to revert the tooling; no storefront changes to undo.
