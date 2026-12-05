# Architecture stage 5 — one supplier Excel, two prices, new items

Pricing rules must be supplied from a private external JSON configuration.
The public repository contains only the generic calculation engine and
arbitrary test-only factors. No actual commercial factors or raw supplier
costs should be committed or included in any public website package.
The owner-approved private configuration chooses independent ordinary and
promotional factors per channel, rounding methods and step. Promotional
prices are used only when positive. Blank/zero promotion means no promotion.
Required prices must be positive. Reject malformed/negative prices, promo
above ordinary price, fractional reference retail and calculated prices
greater than or equal to ordinary retail. Actual discount remains a ratio
of ordinary retail to displayed price.

Run python3 scripts/monthly-price-intake.py PRICE.xlsx --rules /private/rules.json --output /private/new.json.
This is read-only. Exact article AND full name/specs required for existing
item price patch. No guessed IDs. Unknown rows enter provisional new-item
review or possible-existing review when identity, unbound model name or
photobank code conflicts. Missing rows do not cause removals or automatic
stock changes. Exclusions combine the approved catalog policy and the
private extra exclusions; changes to exclusions require separate approval.

New-item workflow: verify exact identity across all records and exclusions,
photobank search for exact article (repeat search if cover missing),
whole assembled ordinary-position three-quarter cover preferred; if no
appropriate whole-product image, manual selection, never a placeholder.
Simple items such as hangers generally 2–3 meaningful views (one verified
image acceptable if only one exists); complex construction gets enough
distinct photos of details, transformations, and dimension drawings.
Verify all views are same variant and packaging. Approve group/category,
gallery and persistent IDs via existing review tools and exact structural
transition. Set new-arrival marker without automatic expiration. Neither
publication nor automated image selection is implemented by this planner.
Designer price projection is calculated in private report; integration with
designer package and canonical update pipeline is a separate step.
