#!/usr/bin/env python3
"""Build a privately reviewed monthly candidate from the canonical catalog.

No writes to the checkout; no deployment. An actual price update is compiled
from one in-memory canonical bundle and checked against independent direct
patches and the complete protected-state guard. Existing gallery bytes,
membership, order, categories, rules and merchandising remain unchanged.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from catalog_policy import ROOT, POLICY, load, validate, writer_lock

def module(name):
    return runpy.run_path(str(ROOT/"scripts"/name))

CAN=module("canonical-catalog.py")
INTAKE=module("monthly-price-intake.py")
GUARD=module("check-catalog-transition.py")
DESIGN=module("export-designer-catalog.py")
MEDIA=module("stage-supplier-media.py")
PRICE_FIELDS={"wholesalePrice","retailPrice","availability"}

def json_sha(doc):
    return hashlib.sha256(json.dumps(doc,ensure_ascii=False,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode()).hexdigest()

def compile_candidate(docs, legacy, updates, designer_updates):
    before=deepcopy(docs)
    original_legacy=deepcopy(legacy)
    bundle=CAN["pack"](deepcopy(docs))
    CAN["assert_roundtrip"](docs,bundle)
    expected=deepcopy(docs)
    candidate_legacy=deepcopy(legacy)
    variant_map={}
    for m in bundle["models"]:
        for item in m["variants"]:
            v=item["full"]
            sid=str(v["sourceId"])
            if sid in variant_map:
                raise ValueError("Duplicate canonical source ID")
            variant_map[sid]=item
    expected_map={}
    for path,doc in expected.items():
        if path==CAN["INDEX"]:
            models=doc["products"]
        elif path.startswith("data/details/"):
            models=doc["products"].values()
        else:
            continue
        for model in models:
            for v in model["variants"]:
                expected_map.setdefault(str(v["sourceId"]),[]).append(v)
    legacy_map={}
    for m in candidate_legacy["products"]:
        for v in m["variants"]:
            sid=str(v["sourceId"])
            if sid in legacy_map:
                raise ValueError("Duplicate legacy ID")
            legacy_map[sid]=v
    seen, designer, changed=set(),{},set()
    policy=docs[CAN["POLICY"]]
    for entry in updates:
        p=entry["patch"]
        if set(p)-({"sourceId","article"}|PRICE_FIELDS) or not {"sourceId","article","wholesalePrice","retailPrice"}<=set(p):
            raise ValueError("Unexpected commercial patch fields")
        sid=str(p["sourceId"])
        if sid in seen or sid not in variant_map:
            raise ValueError("Duplicate or unknown patch ID")
        seen.add(sid)
        item=variant_map[sid]
        full=item["full"]
        if full.get("article")!=p["article"] or full.get("mediaReviewHold") or sid in policy["aliases"]:
            raise ValueError("Stale, hidden or mismatched identity")
        if str(p["article"]) in policy["excludedArticles"]:
            raise ValueError("Excluded article")
        if any(type(p[k]) is not int for k in ("wholesalePrice","retailPrice")) or not 0<p["wholesalePrice"]<p["retailPrice"]:
            raise ValueError("Invalid computed wholesale price")
        if "availability" in p and (not isinstance(p["availability"],str) or not p["availability"].strip()):
            raise ValueError("Blank availability is not an update")
        values={k:p[k] for k in PRICE_FIELDS if k in p}
        if len(expected_map.get(sid,[]))!=2:
            raise ValueError("Variant must appear in both index and detail")
        if any(any(v.get(k)!=x for k,x in values.items()) for v in expected_map[sid]):
            changed.add(sid)
        full.update(values)
        for k in values:
            if k not in item["indexFields"]:
                item["indexFields"].append(k)
            item["indexOverrides"].pop(k,None)
        for v in expected_map[sid]:
            v.update(values)
        if sid in legacy_map:
            old=legacy_map[sid]
            if old.get("article") and str(old["article"])!=p["article"]:
                raise ValueError("Legacy article conflict")
            old.update(values)
    designer_seen=set()
    for entry in designer_updates:
        sid=str(entry["sourceId"])
        if sid in designer_seen or sid not in variant_map:
            raise ValueError("Duplicate or unknown designer ID")
        designer_seen.add(sid)
        full=variant_map[sid]["full"]
        if full.get("article")!=entry["article"] or full.get("mediaReviewHold") or sid in policy["aliases"]:
            raise ValueError("Stale designer shared identity")
        d=entry["designer"]
        if set(d)!={"price","referenceRetail","basis","discountNumerator","discountDenominator"}:
            raise ValueError("Invalid designer calculation")
        if any(type(d[k]) is not int for k in ("price","referenceRetail","discountNumerator","discountDenominator")):
            raise ValueError("Invalid designer price type")
        if not (0<d["price"]<d["referenceRetail"]==d["discountDenominator"]
                and d["referenceRetail"]-d["price"]==d["discountNumerator"]):
            raise ValueError("Inconsistent designer price")
        if sid in seen and d["referenceRetail"]!=full["retailPrice"]:
            raise ValueError("Channel reference price disagreement")
        designer[DESIGN["public_id"]("variant",sid)]={k:d[k] for k in
            ("price","referenceRetail","discountNumerator","discountDenominator")}
    compiled=CAN["compile_bundle"](bundle)
    if compiled!=expected:
        raise ValueError("Canonical compilation disagrees with independently patched documents")
    CAN["assert_roundtrip"](compiled,bundle)
    before["catalog.json"]=original_legacy
    after={**compiled,"catalog.json":candidate_legacy}
    paths=[p for p in compiled if p.startswith("data/details/")]
    fixed_before,comm_before=GUARD["snapshot"](before.__getitem__,paths)
    fixed_after,comm_after=GUARD["snapshot"](after.__getitem__,paths)
    if GUARD["differences"](fixed_before,fixed_after):
        raise ValueError("Protected structure changed")
    for record in GUARD["differences"](comm_before,comm_after):
        if record["key"].rsplit("/",1)[-1] not in seen:
            raise ValueError("Unplanned commercial change")
    return bundle,after,designer,{"matched":len(seen),"changedStorefrontVariants":len(changed),
        "protectedRecords":len(fixed_before),"protectedChanges":0,"designerDelta":len(designer)}

def check_candidate(documents):
    # The full existing media gate runs on the candidate, not on live files.
    with tempfile.TemporaryDirectory(prefix="forma-monthly-check-") as tmp:
        dest=Path(tmp)
        for name in ("scripts","data","audits"):
            shutil.copytree(ROOT/name,dest/name,ignore=shutil.ignore_patterns("__pycache__"))
        (dest/"assets").symlink_to(ROOT/"assets",target_is_directory=True)
        for path,doc in documents.items():
            p=dest/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(CAN["serialized"](doc),encoding="utf-8")
        subprocess.run([sys.executable,str(dest/"scripts/audit-catalog-media.py"),"--gate"],
                       cwd=dest,check=True)

def make_candidate(rows, pricing):
    docs=CAN["source_documents"]()
    legacy=load(ROOT/"catalog.json")
    from archive_guard import apply_archive_guards
    pricing,archive_matches=apply_archive_guards(pricing,rows,wholesale_root=ROOT)
    report=INTAKE["plan"](rows,INTAKE["catalog_records"](),load(POLICY),pricing)
    report["archiveGuard"]=archive_matches["wholesale"]
    # A legacy conflict is isolated in review rather than blocking other valid rows.
    old={str(v["sourceId"]):v for m in legacy["products"] for v in m["variants"]}
    valid=[]
    for entry in report["updates"]:
        patch=entry["patch"]
        v=old.get(str(patch["sourceId"]),{})
        if v.get("article") and str(v["article"])!=patch["article"]:
            report["review"].append({"row":entry["row"],"article":entry["article"],
                "reason":"Legacy article conflict; retain existing prices"})
        else:
            valid.append(entry)
    report["updates"]=valid
    bundle,compiled,designer,stats=compile_candidate(docs,legacy,valid,report["designerUpdates"])
    # Repeat the same monthly update; no accumulated markup or changes.
    _,again,again_designer,again_stats=compile_candidate(
        {k:v for k,v in compiled.items() if k!="catalog.json"},compiled["catalog.json"],valid,report["designerUpdates"])
    if again!=compiled or again_designer!=designer or again_stats["changedStorefrontVariants"]:
        raise ValueError("Monthly import is not idempotent")
    check_candidate(compiled)
    original={**docs,"catalog.json":legacy}
    return bundle,compiled,designer,report,stats,json_sha(original)

def self_test():
    pricing=INTAKE["test_rules"]()
    rules=load(POLICY)
    records=INTAKE["catalog_records"]()
    existing=next(v for v in records if v.get("article") and not v.get("mediaReviewHold")
                  and str(v["sourceId"]) not in rules["aliases"]
                  and str(v["article"]) not in rules["excludedArticles"])
    row={"article":str(existing["article"]),"row":2,
         "name":existing.get("supplierName") or existing["name"],"specs":existing["specs"],
         "wholesale":"1000","wholesalePromo":"","retail":"2000","retailPromo":"0"}
    rows=[row,dict(row,article="987654322",name="TEST NEW ONLY",specs="unique test"),
          dict(row,article="987654321")]
    _,_,designer,report,stats,_=make_candidate(rows,pricing)
    assert stats["matched"]==1 and stats["protectedChanges"]==0 and len(designer)==1
    assert len(report["newCandidates"])==1 and len(report["excluded"])==1
    assert report["notInPriceList"]
    # One invalid channel must not prevent the independently valid one.
    _,_,delta,split,split_stats,_=make_candidate([dict(row,wholesale="0")],pricing)
    assert not split["updates"] and len(delta)==1 and split_stats["protectedChanges"]==0
    _,_,delta,split,split_stats,_=make_candidate([dict(row,retailPromo="-1")],pricing)
    assert len(split["updates"])==1 and not delta and split_stats["protectedChanges"]==0
    print("PASS: actual catalog; canonical price compile, repeat import, hidden exclusions, new-item queue and candidate media gate")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xlsx",type=Path,nargs="?")
    parser.add_argument("--rules",type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    if args.self_test:
        self_test()
        if not args.xlsx:
            return
    if not args.xlsx or not args.rules or not args.output:
        parser.error("Provide XLSX, external --rules and external --output")
    out=CAN["outside"](args.output)
    source=args.xlsx.resolve()
    if ROOT in source.parents:
        raise ValueError("Supplier workbook must remain outside checkout")
    os.umask(0o077)
    with writer_lock():
        base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        if subprocess.check_output(["git","status","--porcelain"],cwd=ROOT,text=True).strip():
            raise ValueError("Use a clean checkout for reproducible monthly candidate")
        rules_hash=hashlib.sha256(args.rules.read_bytes()).hexdigest()
        source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
        pricing=INTAKE["private_rules"](args.rules)
        sheet,header,rows=INTAKE["xlsx_rows"](source)
        bundle,compiled,designer,report,stats,base_hash=make_candidate(rows,pricing)
        current={**CAN["source_documents"](),"catalog.json":load(ROOT/"catalog.json")}
        if (json_sha(current)!=base_hash or hashlib.sha256(source.read_bytes()).hexdigest()!=source_hash
            or hashlib.sha256(args.rules.read_bytes()).hexdigest()!=rules_hash
            or subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()!=base):
            raise ValueError("Source, rules or catalog changed during candidate build")
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="forma-private-",dir=out.parent) as tmp:
            package=Path(tmp)/"candidate"
            package.mkdir(mode=0o700)
            def write(path,doc):
                dest=package/path
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_text(CAN["serialized"](doc),encoding="utf-8")
            write("canonical.json",bundle)
            for path,doc in compiled.items():
                write("storefront/"+path,doc)
            write("new-media-queue.json",{"schemaVersion":1,"kind":"provisional-media-tasks",
                "tasks":[{"article":v["article"],"name":v["name"],"specs":v["specs"],
                          "sources":MEDIA["urls"](v["article"]),
                          "status":"identity-review-before-staging",
                          "groupingKey":v["groupingKey"],
                          "groupingStatus":v["groupingStatus"],
                          "modelGroupingCandidates":v["modelGroupingCandidates"],
                          "proposedGroupArticles":v["proposedGroupArticles"],
                          "requiredSteps":v["requiredSteps"]} for v in report["newCandidates"]]})
            write("designer-price-delta.json",{"schemaVersion":1,"kind":"designer-price-delta",
                "completeCatalog":False,"prices":designer})
            write("private-review.json",{"schemaVersion":1,"baseCommit":base,
                "baseDocumentsSha256":base_hash,"sourceSha256":source_hash,"rulesSha256":rules_hash,
                "ruleVersion":pricing["version"],"sheet":sheet,"headerRow":header,
                "rowCount":len(rows),"candidateSha256":json_sha(compiled),"stats":stats,**report})
            if out.exists():
                raise ValueError("Destination exists")
            package.rename(out)
    print(json.dumps({**stats,**{k:len(v) for k,v in report.items()}},ensure_ascii=False))

if __name__=="__main__":
    main()
