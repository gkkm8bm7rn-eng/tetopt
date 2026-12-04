# Architecture stage 6 — private monthly canonical candidate

No production change. The new tool accepts one external workbook and one
private rules configuration. It updates a single in-memory canonical bundle,
compiles the existing storefront format, checks the result independently
against direct patches, repeats the import to detect cumulative adjustments,
and runs the full media gate in a temporary checkout. All model/variant order,
gallery bytes, categories, exclusions, permanent IDs and merchandising are
protected. Legacy compatibility commercial fields are updated only for the
same verified source ID; a conflicting legacy article is isolated.

Run:
python3 scripts/monthly-candidate.py PRICE.xlsx --rules /private/rules.json --output /private/new-candidate

The external package contains the canonical snapshot, candidate storefront
documents, a private review report with base/candidate/source fingerprints,
and a separate designer PRICE DELTA with only final prices and discount ratios
under designer public IDs. It is not a complete designer release: unmatched
prices must be retained from an independently verified previous designer
snapshot. No supplier price or private pricing factors should be copied to
public repository files. No output is published by this tool.

The real December workbook is private and is not placed in GitHub or CI.
Synthetic self-tests use arbitrary rates and real catalog structure. Full
real-workbook cross-environment matching and final production handoff remain
separate. New candidates require exact identity/photobank verification,
category/group approval and actual visual review; no automatic approvals.
