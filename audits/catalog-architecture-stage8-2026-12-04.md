# Architecture stage 8 — isolated supplier photo intake

Monthly candidates now produce a private provisional photo-task queue.
After confirming that the item is truly new (not an unbound existing variant),
run stage-supplier-media.py with the exact article and an external review
directory. It uses only approved supplier URLs tied to that article.
When the direct ZIP is missing, it searches the exact photobank page for
archive links tied to the same article. Invalid, foreign or unavailable
sources produce a manual hold; no substitute picture is generated.

The staging tool validates ZIP paths, sizes and supported image signatures,
deduplicates byte-identical images, and generates a local review sheet.
It never decides visual correctness, chooses a cover, assigns a source ID,
writes to the website or certifies supplier origin of a supplied local ZIP.
Actual visual inspection and grouping/category approval remain required.

Synthetic tests cover fallback, unavailable sources, unsafe paths and
deduplication; no supplier network call or private media is stored in CI.
