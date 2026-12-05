# Architecture migration — stage 3: reversible canonical compiler

The canonical bundle is internal, not a public download and not an additional
independently edited database. The tool packs the currently approved index and
all detail shards into one document, together with policy and categories.
Each variant has one full record; index-specific field presence and exceptional
values are retained exactly. The original grouping, model order, variant order,
gallery order, unknown metadata, commercial fields and exclusions are preserved.

`python3 scripts/canonical-catalog.py --verify` performs a JSON round trip and
compares every logical value with the live sources. It also checks repacking
the compiler result gives the same canonical bundle.

`--pack /external/new.json` creates an internal snapshot; `--compile
/external/new.json --output /external/new-directory` reconstructs the separate
files outside the checkout. The existing storefront, assets, historical
catalog.json, archive and approval ledger are not replaced or removed.
The compiler is read-only with respect to the repository in this stage.
No source-of-truth switch, designer export or publication has been performed.
