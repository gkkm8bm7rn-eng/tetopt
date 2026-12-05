#!/usr/bin/env python3
"""Read-only monthly XLSX intake and two-channel price planner.
Private output only; no supplier data committed, no site writes or photo approvals.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from catalog_policy import ROOT, POLICY, load, validate
from archive_guard import apply_archive_guards
from name_grouping import annotate_candidates, guard_candidate_construction, self_test as test_grouping
from grouping_review import registry, reviewed_decision, group_review

RULE_KEYS = {"schemaVersion","version","wholesaleRegularFactor","wholesalePromoFactor",
             "designerRegularFactor","designerPromoFactor","wholesaleRound","designerRound",
             "stepRub","wholesaleExcludedArticles","designerExcludedArticles"}
ROUND_MODES = {"ceil":ROUND_CEILING,"half_up":ROUND_HALF_UP}

def validate_rules(doc):
    if not isinstance(doc,dict) or set(doc)!=RULE_KEYS or type(doc["schemaVersion"]) is not int or doc["schemaVersion"]!=2:
        raise ValueError("Invalid private pricing rules schema")
    if not isinstance(doc["version"],str) or not doc["version"].strip():
        raise ValueError("Missing pricing rule version")
    result=dict(doc)
    for k in ("wholesaleRegularFactor","wholesalePromoFactor","designerRegularFactor","designerPromoFactor"):
        if not isinstance(doc[k],str):
            raise ValueError("Price factors must be decimal strings")
        try:
            n=Decimal(doc[k])
        except InvalidOperation as exc:
            raise ValueError("Invalid price factor") from exc
        if not n.is_finite() or not 0<n<=10:
            raise ValueError("Invalid price factor range")
        result[k]=n
    if doc["wholesaleRound"] not in ROUND_MODES or doc["designerRound"] not in ROUND_MODES:
        raise ValueError("Invalid rounding mode")
    if type(doc["stepRub"]) is not int or not 0<doc["stepRub"]<=1000:
        raise ValueError("Invalid rounding step")
    for channel in ("wholesaleExcludedArticles","designerExcludedArticles"):
        extra=doc[channel]
        if not isinstance(extra,list) or any(not isinstance(a,str) or not re.fullmatch(r"[0-9]+",a) for a in extra) or len(set(extra))!=len(extra):
            raise ValueError("Invalid channel exclusions")
    return result

def private_rules(path):
    resolved=path.resolve()
    if resolved==ROOT or ROOT in resolved.parents:
        raise ValueError("Pricing rules must remain outside public checkout")
    return validate_rules(load(resolved))

HEADERS = {
    "article": ("артикул",),
    "name": ("наименование товара",),
    "specs": ("характеристики",),
    "photoBank": ("ссылка на фото банк", "ссылка на фотобанк"),
    "wholesale": ("оптовая цена",),
    "wholesalePromo": ("опт акция", "оптовая акция"),
    "retail": ("розничная цена",),
    "retailPromo": ("розница акция", "розничная акция"),
    "availability": ("наличие",),
}
REQUIRED = {"article","name","specs","wholesale","wholesalePromo","retail","retailPromo"}
NS = {"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p":"http://schemas.openxmlformats.org/package/2006/relationships"}

def norm(value):
    # Deliberately preserve punctuation, decimal separators, packaging and
    # dimension symbols. A changed identity is a review, not a fuzzy match.
    return " ".join(str(value or "").casefold().replace("ё","е").split())

# Explicit piece-count packaging rows are never catalog SKUs. Inspect only
# title/spec text, not ordinary logistics columns; real sets remain products.
_PACK_COUNT = r"\d+\s*(?:шт\.?|штук(?:а|и)?|ед\.?|единиц(?:а|ы)?)"
_PACK_UNIT = r"упак(?:овк(?:е|ах|у|и|а|ок)|\.?)"
_PACK_PATTERN = re.compile(
    r"(?<!\w)" + _PACK_COUNT + r"\s*(?:в|на|/)\s*(?:\d+(?:\s*[-–]\s*(?:х|хъ))?\s*)?(?:одной\s+)?" + _PACK_UNIT + r"(?!\w)"
    r"|(?<!\w)" + _PACK_UNIT + r"\s*[:=–-]?\s*(?:по\s*)?" + _PACK_COUNT + r"(?!\w)"
    r"|(?<!\w)(?:в|на)\s+(?:одной\s+)?" + _PACK_UNIT + r"\s*[:=–-]?\s*(?:по\s*)?" + _PACK_COUNT + r"(?!\w)"
)

def packaging_row(row):
    return any(_PACK_PATTERN.search(norm(row.get(k))) for k in ("name", "specs"))


def article(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.0+)?",value.strip()):
        raise ValueError("Invalid explicit supplier article")
    result=value.strip().split(".")[0]
    if int(result)==0:
        raise ValueError("Zero article")
    return result

def money(value, optional=False):
    if value is None or str(value).strip()=="":
        if optional:
            return None
        raise ValueError("Missing required price")
    try:
        n=Decimal(str(value).strip().replace("\u00a0","").replace(" ","").replace(",","."))
    except InvalidOperation as exc:
        raise ValueError("Invalid price") from exc
    if not n.is_finite() or n<0 or (n==0 and not optional):
        raise ValueError("Nonpositive or nonfinite price")
    # December workbook uses zero in optional promo columns for no promotion.
    return None if n==0 else n

def round_price(n, mode, step):
    return int((n/Decimal(step)).to_integral_value(rounding=mode)*step)

def reference_retail(row):
    r=money(row.get("retail"))
    if r!=r.to_integral_value():
        raise ValueError("Noninteger reference retail price")
    return r

def calculate_wholesale(row, pricing):
    w=money(row.get("wholesale"))
    wp=money(row.get("wholesalePromo"), optional=True)
    r=reference_retail(row)
    if wp is not None and wp>w:
        raise ValueError("Wholesale promotion exceeds regular wholesale")
    step=pricing["stepRub"]
    opt=round_price((wp if wp is not None else w)*pricing["wholesalePromoFactor" if wp is not None else "wholesaleRegularFactor"],
                    ROUND_MODES[pricing["wholesaleRound"]],step)
    if not 0<opt<r:
        raise ValueError("Calculated wholesale price not strictly between zero and ordinary retail")
    return {"price":opt,"referenceRetail":int(r),
            "basis":"wholesalePromo" if wp is not None else "wholesale"}

def calculate_designer(row, pricing):
    r=reference_retail(row)
    rp=money(row.get("retailPromo"), optional=True)
    if rp is not None and rp>r:
        raise ValueError("Retail promotion exceeds regular retail")
    step=pricing["stepRub"]
    designer=round_price((rp if rp is not None else r)*pricing["designerPromoFactor" if rp is not None else "designerRegularFactor"],
                         ROUND_MODES[pricing["designerRound"]],step)
    if not 0<designer<r:
        raise ValueError("Calculated designer price not strictly between zero and ordinary retail")
    return {"price":designer,"referenceRetail":int(r),
            "basis":"retailPromo" if rp is not None else "retail",
            "discountNumerator":int(r)-designer,"discountDenominator":int(r)}

def calculate(row, pricing):
    return {"wholesaleSite":calculate_wholesale(row,pricing),
            "designerSite":calculate_designer(row,pricing)}

def xlsx_rows(path):
    """Read worksheet by header names, not column position; reject ambiguity."""
    with zipfile.ZipFile(path) as z:
        def xml(p):
            return ET.fromstring(z.read(p))
        shared=[]
        if "xl/sharedStrings.xml" in z.namelist():
            shared=["".join(t.text or "" for t in s.findall(".//m:t",NS))
                    for s in xml("xl/sharedStrings.xml").findall("m:si",NS)]
        rels={r.get("Id"):r.get("Target") for r in xml("xl/_rels/workbook.xml.rels").findall("p:Relationship",NS)}
        candidates=[]
        for sheet in xml("xl/workbook.xml").findall("m:sheets/m:sheet",NS):
            target=rels[sheet.get("{"+NS["r"]+"}id")]
            target=posixpath.normpath(target.lstrip("/") if target.startswith("/") else "xl/"+target)
            if not target.startswith("xl/worksheets/"):
                continue
            rows=[]
            for row in xml(target).findall(".//m:sheetData/m:row",NS):
                cells={}
                formulas=set()
                for cell in row.findall("m:c",NS):
                    col=re.sub(r"\d","",cell.get("r"))
                    t=cell.get("t")
                    v=cell.find("m:v",NS)
                    value=v.text if v is not None else None
                    if t=="s" and value is not None:
                        value=shared[int(value)]
                    elif t=="inlineStr":
                        value="".join(n.text or "" for n in cell.findall(".//m:t",NS))
                    if cell.find("m:f",NS) is not None or t=="e":
                        formulas.add(col)
                    cells[col]=value
                rows.append((int(row.get("r")),cells,formulas))
            for idx,(number,cells,_) in enumerate(rows):
                mapped={}
                duplicate=False
                for field,names in HEADERS.items():
                    matches=[c for c,v in cells.items() if norm(v) in names]
                    if len(matches)>1:
                        duplicate=True
                    elif matches:
                        mapped[field]=matches[0]
                if not duplicate and REQUIRED<=set(mapped):
                    candidates.append((sheet.get("name"),number,mapped,rows[idx+1:]))
        if len(candidates)!=1:
            raise ValueError("Expected exactly one worksheet header with all four price columns")
        sheet, header, mapped, rows=candidates[0]
        result=[]
        for num,cells,formulas in rows:
            data={k:cells.get(c) for k,c in mapped.items()}
            if not any(v is not None and str(v).strip() for v in data.values()):
                continue
            data["row"]=num
            if formulas.intersection(mapped.values()):
                data["inputError"]="Formula or Excel error in mapped cells; verify source values"
            result.append(data)
        return sheet,header,result

def catalog_records():
    index=load(ROOT/"data/catalog-index.json")
    shards={p.relative_to(ROOT/"data").as_posix():load(p)
            for p in (ROOT/"data/details").glob("*.json")}
    records=[]
    for m in index["products"]:
        details={str(v["sourceId"]):v for v in shards[m["detailShard"]]["products"][m["id"]]["variants"]}
        for short in m["variants"]:
            v=details[str(short["sourceId"])]
            records.append({**v,"modelId":m["id"],"modelName":m["name"]})
    return records

def plan(rows, records, rules, pricing):
    by_article=defaultdict(list)
    by_identity=defaultdict(list)
    unbound_names=defaultdict(list)
    by_photo=defaultdict(list)
    aliases=rules["aliases"]
    wholesale_excluded=set(map(str,rules["excludedArticles"]))|set(pricing["wholesaleExcludedArticles"])
    designer_excluded=set(pricing["designerExcludedArticles"])
    for v in records:
        if v.get("article"):
            by_article[str(v["article"])].append(v)
        if v.get("photoBankCode"):
            by_photo[str(v["photoBankCode"])].append(v)
        for name in {v.get("supplierName"),v.get("name"),v.get("modelName")}-{None,""}:
            by_identity[norm(name),norm(v.get("specs"))].append(v)
            if not v.get("article"):
                unbound_names[norm(name)].append(v)
    grouping_decisions=registry()
    parsed=[]
    counts=Counter()
    for row in rows:
        try:
            a=article(row.get("article"))
            if not packaging_row(row):
                counts[a]+=1
        except ValueError:
            a=None
        parsed.append((a,row))
    report={k:[] for k in ("updates","designerUpdates","newCandidates","review",
                            "designerReview","excluded","designerExcluded")}
    def add(kind,row,a,reason,**extra):
        report[kind].append({"row":row.get("row"),"article":a,"reason":reason,**extra})
    for a,row in parsed:
        # Owner rule (2026-12-05): ignore packaging articles entirely, even
        # if the plain counterpart is absent or the price/identity is invalid.
        if packaging_row(row):
            reason="Packaging-only row; ignore entirely, use non-packaging article only"
            add("excluded",row,a,reason,exclusionType="packaging")
            add("designerExcluded",row,a,reason,exclusionType="packaging")
            continue
        wx,dx=a in wholesale_excluded,a in designer_excluded
        if wx:
            add("excluded",row,a,"Wholesale archived or excluded; do not activate")
        if dx:
            add("designerExcluded",row,a,"Designer excluded; do not activate")
        if wx and dx:
            continue
        if not a or counts[a]!=1 or row.get("inputError") or not norm(row.get("name")) or not norm(row.get("specs")):
            if not wx:
                add("review",row,a,"Invalid, incomplete, duplicate, or formula-based input")
            if not dx:
                add("designerReview",row,a,"Invalid or ambiguous input; preserve prior designer state")
            continue
        prices,errors={},{}
        for site,fn,excluded in (("wholesaleSite",calculate_wholesale,wx),("designerSite",calculate_designer,dx)):
            if excluded:
                continue
            try:
                prices[site]=fn(row,pricing)
            except ValueError as exc:
                errors[site]=str(exc)
        if wx:
            if not dx:
                add("designerReview",row,a,"Wholesale exclusion is NOT a designer exclusion; verify independent designer membership, retain prior card and price",
                    proposedPrice=prices.get("designerSite"),priceError=errors.get("designerSite"))
            continue
        matching=by_article[a]
        identity={str(v["sourceId"]):v for v in by_identity[norm(row["name"]),norm(row["specs"])]}
        def identity_review(reason,**extra):
            add("review",row,a,reason,**extra)
            if not dx:
                add("designerReview",row,a,reason+"; preserve prior designer state",**extra)
        if matching:
            if len(matching)!=1 or str(matching[0]["sourceId"]) not in identity:
                identity_review("Article/identity mismatch or duplicate")
                continue
            v=matching[0]
            sid=str(v["sourceId"])
            if sid in aliases or v.get("mediaReviewHold"):
                identity_review("Existing hidden or alias variant; do not activate")
                continue
            w=prices.get("wholesaleSite")
            if w:
                patch={"sourceId":v["sourceId"],"article":a,
                       "wholesalePrice":w["price"],"retailPrice":w["referenceRetail"]}
                if norm(row.get("availability")):
                    patch["availability"]=row["availability"]
                add("updates",row,a,"Exact article and full name/specification match",
                    patch=patch,priceBasis=w["basis"])
            else:
                add("review",row,a,errors["wholesaleSite"])
            if not dx:
                if "designerSite" in prices:
                    add("designerUpdates",row,a,"Exact shared identity; designer mapping must be verified before handoff",
                        sourceId=v["sourceId"],designer=prices["designerSite"])
                else:
                    add("designerReview",row,a,errors["designerSite"]+"; retain prior price")
            continue
        # A photobank code is evidence for investigation only, not an article.
        conflicts={str(v["sourceId"]):v for v in [
            *identity.values(),*unbound_names[norm(row["name"])],*by_photo[a]]}
        decision = reviewed_decision(a,row,records,rules,grouping_decisions)
        if decision and set(v.get("modelId") for v in conflicts.values()) - {decision["modelId"]}:
            decision = None
        grouping = group_review(row,conflicts)
        if decision:
            grouping = {"groupingStatus":"existing-model-candidate",
                        "confirmedModelId":decision["modelId"],
                        "reviewedGroupingDecision":decision["decision"],
                        "skuReviewStatus":"identity-review-only"}
        if decision and decision["decision"] != "color-finish-candidate":
            identity_review("Model determined; verify existing SKU/packaging, not a grouping question",
                            possibleSourceIds=decision["possibleSourceIds"], **grouping)
            continue
        # A reviewed different color/finish may enter the provisional media queue.
        # Never override a current exact identity or photobank conflict, even
        # with a historical grouping decision.
        reviewed_color = bool(decision and decision["decision"] == "color-finish-candidate"
                              and not identity and not by_photo[a]
                              and set(v.get("modelId") for v in conflicts.values()) <= {decision["modelId"]})
        if conflicts and not reviewed_color:
            identity_review("Possible existing variant; never create a duplicate",
                            possibleSourceIds=sorted(conflicts), **grouping)
            continue
        add("newCandidates",row,a,"Reviewed color/finish: existing model, provisional SKU" if reviewed_color else "Unmatched article: provisional, not approved for creation",
            name=row["name"],specs=row["specs"],photoBank=row.get("photoBank"),
            prices=prices,priceErrors=errors,availability=row.get("availability"), **grouping,
            requiredSteps=["check-exact-identity-and-all-unbound-variants",
                "check-packaging-dimensions-material-colour-construction",
                "check-existing-model-or-new-group",
                "verify-supplier-photobank-exact-article",
                "review-all-frames-and-full-three-quarter-cover",
                "select-category-and-gallery-by-complexity",
                "approve-structural-transition-and-media","validate-before-publication"])
    report["existingGroupingReview"]=annotate_candidates(report["newCandidates"],records,rules)
    for item in report["newCandidates"]:
        if item.get("confirmedModelId") and item.get("reviewedGroupingDecision") == "color-finish-candidate":
            target = [x for x in item["modelGroupingCandidates"] if x["modelId"] == item["confirmedModelId"]]
            if len(target) != 1:
                raise ValueError("Reviewed group missing from current name index")
            if len(item["modelGroupingCandidates"]) == 1:
                item["groupingStatus"] = "existing-model-candidate"
                item["modelGroupingCandidates"] = target
            else:
                item["groupingStatus"] = "manual-model-choice"
                item.pop("confirmedModelId", None)
    guard_candidate_construction(report['newCandidates'],records,rules)
    seen={a for a,_ in parsed if a}
    report["notInPriceList"]=[{"sourceId":v["sourceId"],"article":v["article"]}
        for v in records if v.get("article") and str(v["article"]) not in seen]
    return report

def test_rules():
    # Arbitrary test-only factors, never production pricing.
    return validate_rules({"schemaVersion":2,"version":"TEST ONLY",
        "wholesaleRegularFactor":"1.07","wholesalePromoFactor":"1.08",
        "designerRegularFactor":"0.83","designerPromoFactor":"0.92",
        "wholesaleRound":"ceil","designerRound":"half_up","stepRub":10,
        "wholesaleExcludedArticles":["987654321"],"designerExcludedArticles":["987654320"]})

def self_test():
    test_grouping()
    from grouping_review import digest, signature, norm as grouping_norm
    vr={"sourceId":1,"modelId":"m","modelName":"Стул Test","name":"Стул Test","specs":"серый"}
    test_row={"name":"Стул Test","specs":"бежевый"}
    reviewed={"modelId":"m","decision":"color-finish-candidate",
              "rowIdentitySha256":digest([grouping_norm(test_row["name"]),grouping_norm(test_row["specs"])]),
              "modelIdentitySha256":digest([signature(vr)]),"possibleSourceIds":["1"]}
    assert reviewed_decision("999",test_row,[vr],{}, {"999":reviewed}) == reviewed
    assert reviewed_decision("999",dict(test_row,specs="поворотный"),[vr],{}, {"999":reviewed}) is None
    assert reviewed_decision("999",test_row,[dict(vr,specs="черный")],{}, {"999":reviewed}) is None
    assert group_review(test_row,{"1":vr})["confirmedModelId"] == "m"
    assert not group_review(dict(test_row,name="Стул Test поворотный"),{"1":vr})
    pricing=test_rules()
    r={"article":"123","row":2,"name":"chair","specs":"red","wholesale":"1000",
       "wholesalePromo":"","retail":"2000","retailPromo":"0"}
    assert calculate(r,pricing)["wholesaleSite"]["price"]==1070
    assert calculate(r,pricing)["designerSite"]["price"]==1660
    assert calculate(dict(r,wholesalePromo="901",retailPromo="1505"),pricing)["wholesaleSite"]["price"]==980
    assert calculate(dict(r,retailPromo="1505"),pricing)["designerSite"]["price"]==1380
    assert calculate(dict(r,retail="2010"),pricing)["designerSite"]["price"]==1670
    assert calculate(dict(r,retailPromo="1500"),pricing)["designerSite"]["discountNumerator"]==620
    assert round_price(Decimal("1005"),ROUND_HALF_UP,10)==1010
    for bad in [dict(r,wholesale="0"),dict(r,retail="0"),dict(r,wholesalePromo="-5"),
                dict(r,retailPromo="NaN"),dict(r,wholesale="2000"),dict(r,retailPromo="3000")]:
        try:
            calculate(bad,pricing)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid price accepted")
    records=[{"sourceId":1,"article":"123","name":"chair","specs":"red"},
             {"sourceId":2,"name":"table","specs":"blue","photoBankCode":"444"},
             {"sourceId":3,"article":"777","name":"shelf","specs":"white"}]
    rules={"aliases":{},"excludedArticles":["20642","11971"]}
    report=plan([r,dict(r,article="444",name="table",specs="blue"),
                 dict(r,article="555",name="lamp",specs="metal"),
                 dict(r,article="987654321"),dict(r,article="20642")],records,rules,pricing)
    assert len(report["updates"])==1 and len(report["review"])==1
    # Packaging-only lines must not enter price, identity, grouping or photo queues.
    for title in ("Стул Асти (4шт.в 2-х упаковках)", "Кресло Urban S (2 шт. в 1 упаковке)",
                  "Стул (1 штука в упаковке)", "Стул (2 штуки в упаковке)",
                  "Стул (упаковка: 2 шт.)", "Стул (в упаковке 2 шт.)"):
        assert packaging_row({"name":title}), title
        q=plan([dict(r,article="987",name=title,wholesale="invalid")],records,rules,pricing)
        assert len(q["excluded"])==len(q["designerExcluded"])==1
        assert q["excluded"][0]["exclusionType"]=="packaging"
        assert not any(q[k] for k in ("updates","designerUpdates","newCandidates","review","designerReview"))
    for title in ("Корзина (набор из 2 штук)", "Шкафы (набор 3 шт.)", "Стол + 2 стула", "Стул"):
        assert not packaging_row({"name":title}), title
    assert packaging_row({"name":"Стул","specs":"2 шт. в упаковке"})
    q=plan([r,dict(r,name="chair (2 шт. в упаковке)")],records,rules,pricing)
    assert len(q["updates"])==len(q["designerUpdates"])==1 and len(q["excluded"])==1
    assert len(report["designerUpdates"])==1 and len(report["designerReview"])==3
    assert len(report["newCandidates"])==1 and len(report["excluded"])==2
    assert report["notInPriceList"]==[{"sourceId":3,"article":"777"}]
    assert not plan([r,r],records,rules,pricing)["updates"]
    assert not plan([dict(r,specs="green")],records,rules,pricing)["updates"]
    split=plan([dict(r,retailPromo="-1")],records,rules,pricing)
    assert len(split["updates"])==1 and not split["designerUpdates"] and len(split["designerReview"])==1
    split=plan([dict(r,wholesale="0")],records,rules,pricing)
    assert not split["updates"] and len(split["designerUpdates"])==1
    split=plan([dict(r,article="987654321",retail="0")],records,rules,pricing)
    assert len(split["excluded"])==1 and len(split["designerReview"])==1 and not split["designerExcluded"]
    split=plan([dict(r,article="987654320",name="other",specs="unique")],records,rules,pricing)
    assert len(split["designerExcluded"])==1 and len(split["newCandidates"])==1
    assert "designerSite" not in split["newCandidates"][0]["prices"]
    # Synthetic real XLSX container, reordered columns, zero promo and blank promo.
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"test.xlsx"
        with zipfile.ZipFile(path,"w") as z:
            z.writestr("xl/workbook.xml",'<workbook xmlns="'+NS["m"]+'" xmlns:r="'+NS["r"]+'"><sheets><sheet name="Price" r:id="r1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels",'<Relationships xmlns="'+NS["p"]+'"><Relationship Id="r1" Target="worksheets/sheet1.xml"/></Relationships>')
            hdr=["Розница Акция","Артикул","Оптовая цена","Характеристики","Розничная цена","Опт Акция","Наименование товара"]
            vals=["0","123","1000","red","2000","","chair"]
            def cells(values,row):
                return "".join('<c r="'+chr(65+i)+str(row)+'" t="inlineStr"><is><t>'+v+'</t></is></c>' for i,v in enumerate(values))
            z.writestr("xl/worksheets/sheet1.xml",'<worksheet xmlns="'+NS["m"]+'"><sheetData><row r="1">'+cells(hdr,1)+'</row><row r="2">'+cells(vals,2)+'</row></sheetData></worksheet>')
        sheet,header,rows=xlsx_rows(path)
        assert sheet=="Price" and header==1 and calculate(rows[0],pricing)==calculate(r,pricing)
    print("PASS: dual pricing, decimal rounding, rejected prices, new candidates, exclusions, duplicates and XLSX header mapping")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xlsx",type=Path,nargs="?")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--rules",type=Path,help="Private pricing configuration outside checkout")
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    if args.self_test:
        self_test()
        if not args.xlsx:
            return
    if not args.xlsx or not args.output or not args.rules:
        parser.error("Provide XLSX, external --rules and new external --output JSON")
    out=args.output.resolve()
    if out==ROOT or ROOT in out.parents or out.exists():
        raise ValueError("Choose new private output outside repository")
    validate()
    pricing=private_rules(args.rules)
    sheet,header,rows=xlsx_rows(args.xlsx)
    pricing,archive_matches=apply_archive_guards(pricing,rows,wholesale_root=ROOT)
    result=plan(rows,catalog_records(),load(POLICY),pricing)
    result["archiveGuard"]=archive_matches["wholesale"]
    doc={"schemaVersion":1,"ruleVersion":pricing["version"],
         "rulesSha256":hashlib.sha256(args.rules.read_bytes()).hexdigest(),
         "sourceSha256":hashlib.sha256(args.xlsx.read_bytes()).hexdigest(),
         "sheet":sheet,"headerRow":header,"rowCount":len(rows),**result}
    out.parent.mkdir(parents=True,exist_ok=True)
    import os
    with os.fdopen(os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
        json.dump(doc,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:len(v) for k,v in result.items()},ensure_ascii=False))

if __name__=="__main__":
    main()
