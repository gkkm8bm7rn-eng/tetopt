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

RULE_VERSION = "2026-11-28-v1"
# Owner's previously archived TETOpt article; keep out of intake even though
# the published catalog-policy.json currently lacks this explicit entry.
ARCHIVED_ARTICLES = {"15068"}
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

def round10(n, mode):
    return int((n/Decimal(10)).to_integral_value(rounding=mode)*10)

def calculate(row):
    w=money(row.get("wholesale"))
    wp=money(row.get("wholesalePromo"), optional=True)
    r=money(row.get("retail"))
    rp=money(row.get("retailPromo"), optional=True)
    if r!=r.to_integral_value():
        raise ValueError("Noninteger reference retail price")
    if wp is not None and wp>w:
        raise ValueError("Wholesale promotion exceeds regular wholesale")
    if rp is not None and rp>r:
        raise ValueError("Retail promotion exceeds regular retail")
    opt=round10((wp if wp is not None else w)*Decimal("1.15"),ROUND_CEILING)
    designer=round10((rp*Decimal("0.90")) if rp is not None else r*Decimal("0.85"),ROUND_HALF_UP)
    if not 0<opt<r or not 0<designer<r:
        raise ValueError("Calculated price not strictly between zero and ordinary retail")
    return {"wholesaleSite":{"price":opt,"referenceRetail":int(r),
                "basis":"wholesalePromo" if wp is not None else "wholesale"},
            "designerSite":{"price":designer,"referenceRetail":int(r),
                "basis":"retailPromo" if rp is not None else "retail",
                "discountNumerator":int(r)-designer,"discountDenominator":int(r)}}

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

def plan(rows, records, rules):
    by_article=defaultdict(list)
    by_identity=defaultdict(list)
    unbound_names=defaultdict(list)
    by_photo=defaultdict(list)
    aliases=rules["aliases"]
    excluded=set(map(str,rules["excludedArticles"]))|ARCHIVED_ARTICLES
    for v in records:
        sid=str(v["sourceId"])
        if v.get("article"):
            by_article[str(v["article"])].append(v)
        if v.get("photoBankCode"):
            by_photo[str(v["photoBankCode"])].append(v)
        for name in {v.get("supplierName"),v.get("name"),v.get("modelName")}-{None,""}:
            by_identity[norm(name),norm(v.get("specs"))].append(v)
            if not v.get("article"):
                unbound_names[norm(name)].append(v)
    parsed=[]
    counts=Counter()
    for row in rows:
        try:
            a=article(row.get("article"))
            counts[a]+=1
        except ValueError:
            a=None
        parsed.append((a,row))
    report={"updates":[],"newCandidates":[],"review":[],"excluded":[]}
    def add(kind,row,a,reason,**extra):
        report[kind].append({"row":row.get("row"),"article":a,"reason":reason,**extra})
    for a,row in parsed:
        if a in excluded:
            add("excluded",row,a,"Archived or excluded supplier article")
            continue
        if not a or counts[a]!=1 or row.get("inputError") or not norm(row.get("name")) or not norm(row.get("specs")):
            add("review",row,a,"Invalid, incomplete, duplicate, or formula-based input")
            continue
        try:
            prices=calculate(row)
        except ValueError as exc:
            add("review",row,a,str(exc))
            continue
        matching=by_article[a]
        identity={str(v["sourceId"]):v for v in by_identity[norm(row["name"]),norm(row["specs"])]}
        if matching:
            if len(matching)!=1 or str(matching[0]["sourceId"]) not in identity:
                add("review",row,a,"Article/identity mismatch or duplicate")
                continue
            v=matching[0]
            sid=str(v["sourceId"])
            if sid in aliases or v.get("mediaReviewHold"):
                add("review",row,a,"Existing hidden or alias variant; do not activate")
                continue
            patch={"sourceId":v["sourceId"],"article":a,
                   "wholesalePrice":prices["wholesaleSite"]["price"],
                   "retailPrice":prices["wholesaleSite"]["referenceRetail"]}
            if norm(row.get("availability")):
                patch["availability"]=row["availability"]
            add("updates",row,a,"Exact article and full name/specification match",
                patch=patch,designer=prices["designerSite"],priceBasis=prices["wholesaleSite"]["basis"])
            continue
        # A photobank code is evidence for investigation only, not an article.
        conflicts={str(v["sourceId"]):v for v in [
            *identity.values(),*unbound_names[norm(row["name"])],*by_photo[a]]}
        if conflicts:
            add("review",row,a,"Possible existing variant; never create a duplicate",
                possibleSourceIds=sorted(conflicts))
            continue
        add("newCandidates",row,a,"Unmatched article: provisional, not approved for creation",
            name=row["name"],specs=row["specs"],photoBank=row.get("photoBank"),
            prices=prices,availability=row.get("availability"),
            requiredSteps=["check-exact-identity-and-all-unbound-variants",
                "check-packaging-dimensions-material-colour-construction",
                "check-existing-model-or-new-group",
                "verify-supplier-photobank-exact-article",
                "review-all-frames-and-full-three-quarter-cover",
                "select-category-and-gallery-by-complexity",
                "approve-structural-transition-and-media","validate-before-publication"])
    seen={a for a,_ in parsed if a}
    report["notInPriceList"]=[{"sourceId":v["sourceId"],"article":v["article"]}
        for v in records if v.get("article") and str(v["article"]) not in seen]
    # No absence-derived deletes, no guessed IDs, and no price or media writes.
    return report

def self_test():
    r={"article":"123","row":2,"name":"chair","specs":"red","wholesale":"1000",
       "wholesalePromo":"","retail":"2000","retailPromo":"0"}
    assert calculate(r)["wholesaleSite"]["price"]==1150
    assert calculate(r)["designerSite"]["price"]==1700
    assert calculate(dict(r,wholesalePromo="901",retailPromo="1505"))["wholesaleSite"]["price"]==1040
    assert calculate(dict(r,retailPromo="1505"))["designerSite"]["price"]==1350
    assert calculate(dict(r,retail="2010"))["designerSite"]["price"]==1710
    assert calculate(dict(r,retailPromo="1500"))["designerSite"]["discountNumerator"]==650
    assert round10(Decimal("1005"),ROUND_HALF_UP)==1010
    for bad in [dict(r,wholesale="0"),dict(r,retail="0"),dict(r,wholesalePromo="-5"),
                dict(r,retailPromo="NaN"),dict(r,wholesale="2000"),dict(r,retailPromo="3000")]:
        try:
            calculate(bad)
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
                 dict(r,article="15068"),dict(r,article="20642")],records,rules)
    assert len(report["updates"])==1 and len(report["review"])==1
    assert len(report["newCandidates"])==1 and len(report["excluded"])==2
    assert report["notInPriceList"]==[{"sourceId":3,"article":"777"}]
    assert not plan([r,r],records,rules)["updates"]
    assert not plan([dict(r,specs="green")],records,rules)["updates"]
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
        assert sheet=="Price" and header==1 and calculate(rows[0])==calculate(r)
    print("PASS: dual pricing, decimal rounding, rejected prices, new candidates, exclusions, duplicates and XLSX header mapping")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xlsx",type=Path,nargs="?")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    if args.self_test:
        self_test()
        if not args.xlsx:
            return
    if not args.xlsx or not args.output:
        parser.error("Provide XLSX and new external --output JSON")
    out=args.output.resolve()
    if out==ROOT or ROOT in out.parents or out.exists():
        raise ValueError("Choose new private output outside repository")
    validate()
    sheet,header,rows=xlsx_rows(args.xlsx)
    result=plan(rows,catalog_records(),load(POLICY))
    doc={"schemaVersion":1,"ruleVersion":RULE_VERSION,
         "sourceSha256":hashlib.sha256(args.xlsx.read_bytes()).hexdigest(),
         "sheet":sheet,"headerRow":header,"rowCount":len(rows),**result}
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf-8") as f:
        json.dump(doc,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:len(v) for k,v in result.items()},ensure_ascii=False))

if __name__=="__main__":
    main()
