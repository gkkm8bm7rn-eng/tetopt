#!/usr/bin/env python3
"""Read a supplier XLSX into an UNAPPROVED master-catalog price batch.
No catalog writes, no automatic product creation, no markup on sale prices.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from openpyxl import load_workbook, Workbook

MAX_RUBLES = 10**12
SITES = ("tetopt", "forma")
PRICE_KEYS = {"tetopt": ("wholesalePrice", "retailPrice"),
              "forma": ("retailPrice", "designerPrice", "designerDiscountPercent")}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def article(cell):
    x = cell.value
    if cell.data_type in ("f", "e") or isinstance(x, bool) or x is None:
        raise ValueError("invalid_article")
    if isinstance(x, int):
        if not 0 <= x < 10**15 or cell.number_format not in ("General", "0"):
            raise ValueError("ambiguous_numeric_article")
        x = str(x)
    if not isinstance(x, str) or not re.fullmatch(r"[^\s\x00-\x1f]{1,100}", x.strip()):
        raise ValueError("invalid_article")
    return x.strip()

def rubles(cell):
    x = cell.value
    if cell.data_type in ("f", "e") or isinstance(x, bool) or x is None:
        raise ValueError("invalid_price")
    if isinstance(x, str):
        x = x.strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "").replace(",", ".")
        if not re.fullmatch(r"\d+(?:\.\d+)?", x):
            raise ValueError("invalid_price")
    try:
        n = Decimal(str(x))
    except InvalidOperation:
        raise ValueError("invalid_price")
    if not n.is_finite() or not 0 < n <= MAX_RUBLES or n != n.to_integral_value():
        raise ValueError("price_requires_review")
    return int(n)

def load_master(root):
    root = Path(root)
    raw = (root / "master.json").read_bytes()
    checksum = sha(raw)
    if checksum != (root / "master.sha256").read_text().strip():
        raise ValueError("master_checksum_mismatch")
    m = json.loads(raw)
    if m.get("schemaVersion") != 1:
        raise ValueError("unsupported_master")
    return m, checksum

def prepare(master, workbook, sheet, header_row, article_header, wholesale_header,
            retail_header, discount, discount_header, batch_id):
    m, checksum = load_master(master)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", batch_id):
        raise ValueError("invalid_batch_id")
    if any(h.get("batchId") == batch_id for h in m.get("history", [])):
        raise ValueError("batch_already_imported")
    if (discount is None) == (discount_header is None):
        raise ValueError("choose_exactly_one_discount_mode")
    if discount is not None and discount not in (10, 15):
        raise ValueError("discount_must_be_10_or_15")
    workbook = Path(workbook)
    if workbook.suffix.lower() != ".xlsx":
        raise ValueError("xlsx_required")
    if workbook.stat().st_size > 100 * 1024 * 1024:
        raise ValueError("workbook_too_large")
    raw_hash = sha(workbook.read_bytes())
    wb = load_workbook(workbook, data_only=False, read_only=False, keep_links=False)
    try:
        if sheet not in wb.sheetnames:
            raise ValueError("unknown_sheet")
        ws = wb[sheet]
        if ws.sheet_state != "visible" or not 1 <= header_row <= ws.max_row or ws.max_row > 100000 or ws.max_column > 256:
            raise ValueError("invalid_sheet_dimensions_or_visibility")
        fields = {"article": article_header, "wholesale": wholesale_header, "retail": retail_header}
        if discount_header is not None:
            fields["discount"] = discount_header
        if len(set(fields.values())) != len(fields):
            raise ValueError("duplicate_column_mapping")
        headers = defaultdict(list)
        for c in ws[header_row]:
            if isinstance(c.value, str) and c.data_type != "f":
                headers[c.value.strip()].append(c.column)
        cols = {}
        for k, title in fields.items():
            found = headers[title]
            if len(found) != 1:
                raise ValueError("missing_or_ambiguous_header:" + title)
            cols[k] = found[0]
        if any(ws.column_dimensions[ws.cell(header_row, c).column_letter].hidden for c in cols.values()):
            raise ValueError("hidden_mapped_column")
        catalog = defaultdict(list)
        ids = Counter()
        for p in m["catalog"]["index"]["products"]:
            for v in p["variants"]:
                sid = str(v["sourceId"])
                ids[sid] += 1
                a = v.get("article")
                if a is not None and str(a).strip():
                    catalog[str(a).strip()].append((p, v))
        if any(n != 1 for n in ids.values()):
            raise ValueError("duplicate_master_source_id")
        policy = m.get("policy", {})
        retired_articles = {str(a).strip() for a in policy.get("excludedArticles", [])}
        retired_ids = {str(a) for a in policy.get("removedSourceIds", [])}
        retired_models = set(policy.get("removedModels", []))
        rows = []
        for n in range(header_row + 1, ws.max_row + 1):
            cells = {k: ws.cell(n, c) for k, c in cols.items()}
            if all(c.value is None or c.value == "" for c in cells.values()):
                continue
            try:
                a = article(cells["article"])
            except ValueError as exc:
                rows.append((n, None, cells, str(exc)))
                continue
            rows.append((n, a, cells, "hidden_row" if ws.row_dimensions[n].hidden else None))
        seen = Counter(a for _, a, _, _ in rows if a is not None)
        updates, report_rows = [], []
        for n, a, cells, error in rows:
            rec = {"row": n, "article": a}
            reason = error
            if reason is None and seen[a] > 1:
                reason = "duplicate_workbook_article"
            if reason is None and a in retired_articles:
                reason = "archived_article"
            hits = catalog.get(a, [])
            if reason is None and len(hits) != 1:
                reason = "unknown_article_new_product_review" if not hits else "ambiguous_master_article"
            if reason is None:
                p, v = hits[0]
                sid = str(v["sourceId"])
                rec["sourceId"] = v["sourceId"]
                if sid in retired_ids or p["id"] in retired_models:
                    reason = "archived_identity"
            if reason is None:
                try:
                    wholesale = rubles(cells["wholesale"])
                    retail = rubles(cells["retail"])
                    d = discount if discount is not None else rubles(cells["discount"])
                    if d not in (10, 15):
                        raise ValueError("discount_must_be_10_or_15")
                    numerator = retail * (100 - d)
                    if numerator % 100:
                        raise ValueError("designer_rounding_requires_review")
                    proposed = {
                        "tetopt": {"wholesalePrice": wholesale, "retailPrice": retail},
                        "forma": {"retailPrice": retail, "designerPrice": numerator // 100,
                                  "designerDiscountPercent": d}
                    }
                    expected = {}
                    for site in SITES:
                        current = m["pricing"][site].get(sid, {})
                        if any(k not in current for k in PRICE_KEYS[site]):
                            raise ValueError("incomplete_existing_price_tuple")
                        expected[site] = {k: current[k] for k in PRICE_KEYS[site]}
                    rec["old"] = expected
                    rec["new"] = proposed
                    if proposed == expected:
                        rec["status"] = "unchanged"
                    else:
                        # Keep a complete tuple only for a site whose prices change.
                        changed = {s: proposed[s] for s in SITES if proposed[s] != expected[s]}
                        updates.append({"sourceId": v["sourceId"], "article": a,
                                        "expected": expected, "prices": changed})
                        rec["status"] = "proposed"
                    if proposed["forma"]["designerPrice"] < wholesale:
                        rec["warning"] = "designer_price_below_tetopt_wholesale"
                except ValueError as exc:
                    reason = str(exc)
            if reason is not None:
                rec.update(status="blocked", reason=reason)
            report_rows.append(rec)
        batch = {"schemaVersion": 1, "expectedMasterHash": checksum,
                 "source": workbook.name + " SHA-256 " + raw_hash,
                 "batchId": batch_id, "reviewed": False, "updates": updates}
        report = {"schemaVersion": 1, "batchId": batch_id, "masterHash": checksum,
                  "workbookSha256": raw_hash, "sheet": sheet, "headerRow": header_row,
                  "priceMode": "approved_sale_wholesale_no_markup",
                  "discount": discount, "discountHeader": discount_header,
                  "statusCounts": dict(Counter(r["status"] for r in report_rows)),
                  "blockedReasons": dict(Counter(r["reason"] for r in report_rows if r["status"] == "blocked")),
                  "missingMasterArticles": sum(not v.get("article") for p in m["catalog"]["index"]["products"] for v in p["variants"]),
                  "rows": report_rows}
        return batch, report
    finally:
        wb.close()

def save_draft(batch, report, out, master, workbook):
    out = Path(out).resolve()
    master = Path(master).resolve()
    workbook = Path(workbook).resolve()
    if out == master or master in out.parents or out == workbook:
        raise ValueError("output_must_be_separate_from_inputs")
    if out.exists():
        raise ValueError("output_exists")
    out.mkdir(parents=False, mode=0o700)
    try:
        for name, value in (("batch.json", batch), ("review-report.json", report)):
            with (out / name).open("x", encoding="utf-8") as f:
                json.dump(value, f, ensure_ascii=False, indent=2)
                f.write("\n")
    except Exception:
        import shutil
        shutil.rmtree(out)
        raise

def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        r = Path(tmp)
        master = r / "master"
        master.mkdir()
        articles = ["25761", "25792", "25799", "00123", "DUP", "ROUND", "FORMULA", "HIDDEN", "RETIRED"]
        products = []
        prices = {s: {} for s in SITES}
        for n, a in enumerate(articles, 1):
            v = {"sourceId": n, "article": a}
            products.append({"id": "m" + str(n), "detailShard": "details/001.json", "variants": [v]})
            prices["tetopt"][str(n)] = {"wholesalePrice": 100, "retailPrice": 200}
            prices["forma"][str(n)] = {"retailPrice": 200, "designerPrice": 170, "designerDiscountPercent": 15}
        m = {"schemaVersion": 1, "catalog": {"index": {"products": products, "stats": {"models":len(products),"variants":len(products)}},
             "details": {"details/001.json": {"products": {p["id"]: p for p in products}}},
             "routing": {}, "categories": {}}, "pricing": prices, "media": {}, "base": {},
             "revisions": {"tetopt": {}, "forma": {}}, "variantRevisions": {}, "touchedShards": [],
             "policy": {"excludedArticles": ["ARCHIVED"], "removedSourceIds":[9]}, "history": []}
        data = (json.dumps(m) + "\n").encode()
        (master / "master.json").write_bytes(data)
        (master / "master.sha256").write_text(sha(data) + "\n")
        wb = Workbook()
        ws = wb.active
        ws.title = "Price"
        ws.append(["Артикул", "Цена опт", "Цена розница", "Скидка"])
        for row in [
            [25761, 13200, 22000, 15], [25792, 147550, 256600, 15],
            [25799, 21390, 37200, 10], ["00123", 100, 200, 15],
            ["DUP", 100, 200, 15], ["DUP", 100, 200, 15],
            ["ROUND", 100, 201, 15], ["FORMULA", "=100+50", 200, 15],
            ["HIDDEN", 100, 200, 15], ["ARCHIVED", 100, 200, 15],
            ["RETIRED", 100, 200, 15], ["NEW", 100, 200, 15],
            ["", 100, 200, 15]
        ]: ws.append(row)
        ws.row_dimensions[10].hidden = True
        xlsx = r / "prices.xlsx"
        wb.save(xlsx)
        wb.close()
        args = (master, xlsx, "Price", 1, "Артикул", "Цена опт", "Цена розница", None, "Скидка", "test")
        batch, report = prepare(*args)
        assert not batch["reviewed"] and len(batch["updates"]) == 3
        assert [x["prices"]["tetopt"]["wholesalePrice"] for x in batch["updates"]] == [13200,147550,21390]
        assert [x["prices"]["forma"]["designerPrice"] for x in batch["updates"]] == [18700,218110,33480]
        assert report["statusCounts"] == {"proposed":3,"unchanged":1,"blocked":9}
        assert report["blockedReasons"] == {"duplicate_workbook_article":2,"designer_rounding_requires_review":1,
            "invalid_price":1,"hidden_row":1,"archived_article":1,"archived_identity":1,
            "unknown_article_new_product_review":1,"invalid_article":1}
        out = r / "draft"
        save_draft(batch, report, out, master, xlsx)
        try:
            save_draft(batch, report, out, master, xlsx)
        except ValueError as exc:
            assert str(exc) == "output_exists"
        else:
            raise AssertionError("overwrite allowed")
        script = Path(__file__).with_name("master-catalog.cjs")
        rejected = subprocess.run(["node", str(script), "intake", str(master), str(out/"batch.json"), str(r/"rejected")], capture_output=True)
        assert rejected.returncode and not (r/"rejected").exists()
        batch["reviewed"] = True
        (out/"approved.json").write_text(json.dumps(batch))
        subprocess.run(["node", str(script), "intake", str(master), str(out/"approved.json"), str(r/"updated")], check=True, capture_output=True)
        updated, _ = load_master(r/"updated")
        assert updated["pricing"]["tetopt"]["1"]["wholesalePrice"] == 13200
        assert updated["pricing"]["forma"]["2"]["designerPrice"] == 218110
        assert updated["pricing"]["forma"]["3"]["designerPrice"] == 33480
        assert updated["pricing"]["tetopt"]["4"] == prices["tetopt"]["4"]
        assert updated["catalog"]["index"]["products"] == products
        assert (master/"master.json").read_bytes() == data
        (master/"master.sha256").write_text("0"*64)
        try:
            prepare(*args)
        except ValueError as exc:
            assert str(exc) == "master_checksum_mismatch"
        else:
            raise AssertionError("bad master accepted")
        print("PASS Excel price adapter: exact SKU, no double markup, normal/promo discount, blocked rows, immutable master and actual intake compatibility")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--master", type=Path)
    parser.add_argument("--xlsx", type=Path)
    parser.add_argument("--sheet")
    parser.add_argument("--header-row", type=int)
    parser.add_argument("--article-header", default="Артикул")
    parser.add_argument("--wholesale-header", default="Цена опт")
    parser.add_argument("--retail-header", default="Цена розница")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--discount", type=int, choices=[10, 15])
    group.add_argument("--discount-header")
    parser.add_argument("--batch-id")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return
    if any(getattr(args,k) is None for k in ("master","xlsx","sheet","header_row","batch_id","output")):
        parser.error("master, xlsx, sheet, header-row, batch-id, output required")
    batch, report = prepare(args.master,args.xlsx,args.sheet,args.header_row,args.article_header,
                            args.wholesale_header,args.retail_header,args.discount,args.discount_header,args.batch_id)
    save_draft(batch,report,args.output,args.master,args.xlsx)
    print(json.dumps({"reviewed":False,"statusCounts":report["statusCounts"],"blockedReasons":report["blockedReasons"]},ensure_ascii=False))

if __name__ == "__main__":
    main()
