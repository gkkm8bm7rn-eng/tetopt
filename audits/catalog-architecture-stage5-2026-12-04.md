# Architecture stage 5 — one supplier Excel, two prices, new items

Owner pricing decisions of 28 November 2026:
- Wholesale storefront: positive promotional wholesale, else ordinary wholesale,
  multiplied by 1.15; round upward to next RUB 10. Ordinary retail is reference.
- Designer storefront: positive promotional retail × 0.90, else ordinary retail
  × 0.85; round half up to nearest RUB 10. Ordinary retail is reference and
  actual discount is (ordinary retail minus displayed price) / ordinary retail.
- December workbook header uses "Опт Акция" and "Розница Акция"; blank or zero
  in promotional fields means no promotion. Required prices must be positive.
  Conservative new safeguards: malformed/negative prices, promo above ordinary
  price, fractional reference retail and calculated prices >= ordinary retail
  are reviewed instead of applied. Display rounding of discount percent is
  not assumed; exact numerator/denominator retained.
- Source supplier prices are private inputs. Never commit original Excel,
  private intake reports or raw supplier costs to public repo or designer export.

Run python3 scripts/monthly-price-intake.py PRICE.xlsx --output /private/new.json.
This is a read-only plan; no production writes. Exact article AND full
name/specs required for existing item price patch. No new inferred IDs.
Unknown rows enter provisional new-item review, or possible-existing review
if identity, unbound model name or photobank code conflicts. Missing rows
do not cause removals or automatic stock changes. 15068 is also excluded
from intake under prior owner archival decision; current main policy lacks
that explicit article, so review before any separate policy change.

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
