# Architecture migration — stage 4: separate designer package

`python3 scripts/export-designer-catalog.py --verify` validates the full approved
visible assortment and builds its allowlisted representation in memory.
`--output /external/new-directory` creates a catalog JSON and sanitized-name
WebP media files outside the checkout. Nothing is sent to another repository.
No prices, stock, supplier articles, supplierName, internal source IDs, review
records, or original media paths are exported. Public UUIDs are deterministic
identifiers, not access control. The original storefront is untouched.

WebP compressed image and color profile chunks are preserved, EXIF/XMP removed.
This is not a guarantee of supplier anonymity: logos, text visible in photos,
public product names/specifications and color profile metadata need independent
review before any external handoff. Unknown/animated formats fail closed.
