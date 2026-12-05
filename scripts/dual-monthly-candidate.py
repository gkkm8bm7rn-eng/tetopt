#!/usr/bin/env python3
"""Build both private catalog candidates from a single supplier workbook.

This is a candidate builder, never a deployment. Source repositories, private
rules and workbook remain separate. Snapshot mode checks Git object metadata,
not actual photo bytes; only a full checkout can run the wholesale media gate.
"""
import argparse, copy, hashlib, json, os, re, runpy, subprocess, tempfile
from pathlib import Path
from collections import defaultdict
from catalog_policy import ROOT, POLICY, AUDIT, load
W=runpy.run_path(str(ROOT/"scripts/monthly-candidate.py"))
D=runpy.run_path(str(ROOT/"scripts/designer-monthly-candidate.py"))
SHARED=runpy.run_path(str(ROOT/"scripts/project-shared-designer-catalog.py"))
SUPPLEMENT=runpy.run_path(str(ROOT/"scripts/supplemental-price-guard.py"))
I=W["INTAKE"]
KNOWN_TITLES={"model-142","model-150","model-153","model-112"}
KNOWN_BINDINGS={1779:"25895",1780:"25967",1872:"25656",1875:"25909",1876:"26038",1877:"26039"}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,doc):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(W["CAN"]["serialized"](doc),encoding="utf-8")
def read_designer(root):
    index=load(root/"data/catalog-index.json")
    shards={p.relative_to(root/"data").as_posix():load(p) for p in (root/"data/details").glob("*.json")}
    routing=root/"data/catalog-routing.json"
    if routing.is_file():
        route=load(routing)
        if route.get("schemaVersion")!=1 or not isinstance(route.get("aliases"),dict):
            raise ValueError("Invalid shared catalog routing")
        ids={str(v["sourceId"]) for m in index["products"] for v in m["variants"]}
        if not set(map(str,route["aliases"].values()))<=ids or set(route["aliases"])&ids:
            raise ValueError("Invalid shared catalog aliases")
        return index,shards,set()
    app=(root/"app.js").read_text(encoding="utf-8")
    match=re.search(r"const DECEMBER_VARIANT_ALIASES=new Map\((.*?)\);",app)
    if not match or "const UNPUBLISHED_SOURCE_IDS=new Set(DECEMBER_VARIANT_ALIASES.keys());" not in app:
        raise ValueError("Designer visibility policy needs explicit review")
    pairs=json.loads(match.group(1))
    if any(not isinstance(p,list) or len(p)!=2 or any(type(n) is not int for n in p) for p in pairs):
        raise ValueError("Unexpected designer alias format")
    aliases=dict(pairs)
    if len(aliases)!=len(pairs):raise ValueError("Duplicate designer alias")
    ids={v["sourceId"] for m in index["products"] for v in m["variants"]}
    if not set(aliases.values())<=ids or set(aliases)&set(aliases.values()):
        raise ValueError("Invalid designer alias targets")
    return index,shards,set(map(str,aliases))
def repair_december(index,shards,rows,records):
    """Only the six exact evidence-backed bindings and four already-displayed
    title synchronizations from the December audit. Never infer a new article."""
    index=copy.deepcopy(index);shards=copy.deepcopy(shards)
    by_article=defaultdict(list)
    for r in rows:
        if not I["packaging_row"](r):by_article[str(r.get("article"))].append(r)
    wr={v["sourceId"]:v for v in records}
    present=defaultdict(list)
    for m in index["products"]:
        for v in m["variants"]:
            if v.get("article"):present[str(v["article"])].append(v["sourceId"])
    report={"titleSync":[],"articleBindings":[]}
    norm=I["norm"]
    for m in index["products"]:
        d=shards[m["detailShard"]]["products"][m["id"]]
        if d["name"]!=m["name"]:
            if m["id"] not in KNOWN_TITLES or m["name"]!=d["name"]+" — поворотная опора":
                raise ValueError("Unexpected designer model title difference: "+m["id"])
            report["titleSync"].append(m["id"]);d["name"]=m["name"]
        full={v["sourceId"]:v for v in d["variants"]}
        for v in m["variants"]:
            sid=v["sourceId"]
            if sid not in KNOWN_BINDINGS:continue
            f=full[sid];a=KNOWN_BINDINGS[sid]
            if str(v.get("article"))==str(f.get("article"))==a:continue
            if v.get("article") or f.get("article") or present.get(a):
                raise ValueError("Conflicting designer article: "+a)
            matching=by_article[a];w=wr.get(sid,{})
            if len(matching)!=1 or matching[0].get("inputError") or str(w.get("article"))!=a or str(w.get("photoBankCode"))!=a or str(f.get("photoBankCode"))!=a:
                raise ValueError("Missing independent article evidence: "+a)
            r=matching[0]
            if not norm(r.get("name")) or not norm(r.get("specs")) or norm(r["name"])!=norm(f["name"]) or norm(r["name"])!=norm(w.get("supplierName") or w.get("name")) or any(norm(x.get("specs"))!=norm(r["specs"]) for x in (v,f,w)):
                raise ValueError("Article evidence identity mismatch: "+a)
            v.update(article=a,supplierName=r["name"]);f.update(article=a,supplierName=r["name"])
            present[a].append(sid)
            report["articleBindings"].append({"sourceId":sid,"article":a})
    return index,shards,report
def tree_gate():
    manifest=load(AUDIT)
    tree={}
    for line in (ROOT/"asset-git-tree.tsv").read_text().splitlines():
        if "\t" not in line:raise ValueError("Malformed asset tree")
        meta,path=line.split("\t",1);parts=meta.split()
        if len(parts)!=3 or parts[1]!="blob" or path in tree:raise ValueError("Invalid asset tree entry")
        tree[path]=parts[2]
    count=0
    for row in manifest["rows"]:
        paths,hashes=row["galleryPaths"],row["galleryBlobs"]
        if len(paths)!=len(hashes):raise ValueError("Mismatched gallery metadata")
        for p,h in zip(paths,hashes):
            if tree.get(p)!=h:raise ValueError("Gallery Git object mismatch: "+p)
            count+=1
    return count
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("xlsx",type=Path);p.add_argument("--rules",type=Path,required=True)
    p.add_argument("--designer-root",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--repair-known-december-designer",action="store_true")
    p.add_argument("--snapshot-audit",action="store_true")
    p.add_argument("--supplement-registry",type=Path,help="Private approved supplemental price source registry")
    a=p.parse_args();designer_root=a.designer_root.resolve();out=a.output.resolve()
    if out.exists() or any(out==q or q in out.parents for q in (ROOT,designer_root)):p.error("Use a new private output outside both source directories")
    for f in (a.xlsx.resolve(),a.rules.resolve(),*( [a.supplement_registry.resolve()] if a.supplement_registry else [] )):
        if any(f==q or q in f.parents for q in (ROOT,designer_root)):p.error("Private workbook and rules must remain outside source directories")
    os.umask(0o077)
    source_hash,rules_hash=sha(a.xlsx),sha(a.rules)
    pricing=I["private_rules"](a.rules);sheet,header,rows=I["xlsx_rows"](a.xlsx)
    docs=W["CAN"]["source_documents"]();legacy=load(ROOT/"catalog.json");records=I["catalog_records"]()
    wholesale_policy=load(POLICY)
    required_supplements={str(v["article"]) for v in records if v.get("commercialSource")=="supplemental"}
    if required_supplements and not a.supplement_registry:raise ValueError("Private supplemental registry required for active supplemental items")
    supplement_hash=None;supplement_review={"overlaid":[],"conflicts":[],"pending":[]}
    if a.supplement_registry:
        supplement_hash=sha(a.supplement_registry)
        reg=load(a.supplement_registry)
        if not required_supplements<=set(reg["records"]):raise ValueError("Missing active supplemental source")
        rows,supplement_review=SUPPLEMENT["overlay"](rows,reg,records,wholesale_policy["aliases"])
    from archive_guard import apply_archive_guards
    pricing,archive_matches=apply_archive_guards(pricing,rows,wholesale_root=ROOT)
    # The master decides assortment. Separate price validity is not a visibility rule.
    legacy_designer_price_exclusions=list(pricing["designerExcludedArticles"])
    pricing["designerExcludedArticles"]=sorted(set(pricing["wholesaleExcludedArticles"])|set(wholesale_policy["excludedArticles"]))
    report=I["plan"](rows,records,wholesale_policy,pricing)
    report["archiveGuard"]=archive_matches["wholesale"]
    report["supplementalSourceReview"]=supplement_review
    # Use the same legacy-conflict rule as the standalone monthly candidate.
    old={str(v["sourceId"]):v for m in legacy["products"] for v in m["variants"]}
    kept=[]
    for e in report["updates"]:
        patch=e["patch"];v=old.get(str(patch["sourceId"]),{})
        if v.get("article") and str(v["article"])!=patch["article"]:
            report["review"].append({"row":e["row"],"article":e["article"],"reason":"Legacy article conflict; retain prior price"})
        else:kept.append(e)
    report["updates"]=kept
    bundle,compiled,delta,stats=W["compile_candidate"](docs,legacy,kept,report["designerUpdates"])
    _,again,again_delta,again_stats=W["compile_candidate"]({k:v for k,v in compiled.items() if k!="catalog.json"},compiled["catalog.json"],kept,report["designerUpdates"])
    if compiled!=again or delta!=again_delta or again_stats["changedStorefrontVariants"]:raise ValueError("Non-idempotent wholesale candidate")
    if a.snapshot_audit:
        gallery_count=tree_gate();level="snapshot-git-object-metadata-only"
    else:
        W["check_candidate"](compiled);gallery_count=None;level="full-wholesale-media-gate"
    di,ds,hidden=read_designer(designer_root)
    repair={"titleSync":[],"articleBindings":[]}
    if a.repair_known_december_designer:di,ds,repair=repair_december(di,ds,rows,records)
    fi,fd,dr=D["prepare"](di,ds,rows,pricing,hidden)
    dr["archiveGuard"]=archive_matches["wholesale"]
    dr["formerDesignerPriceExclusionCount"]=len(legacy_designer_price_exclusions)
    if D["prepare"](fi,fd,rows,pricing,hidden)[:2]!=(fi,fd):raise ValueError("Non-idempotent designer candidate")
    # Price results are applied to the master structure, never the old designer layout.
    shared_docs,shared_report=SHARED["projection"](compiled["data/catalog-index.json"],
        {k.removeprefix("data/"):v for k,v in compiled.items() if k.startswith("data/details/")},
        compiled["data/catalog-policy.json"],compiled["data/category-assignments.json"],fi)
    shared_ids={str(v["sourceId"]) for m in shared_docs["data/catalog-index.json"]["products"] for v in m["variants"]}
    dr["visibleAppliedCount"]=sum(str(x["sourceId"]) in shared_ids for x in dr["applied"])
    dr["outsideSharedCatalogAppliedCount"]=len(dr["applied"])-dr["visibleAppliedCount"]
    if sha(a.xlsx)!=source_hash or sha(a.rules)!=rules_hash or (a.supplement_registry and sha(a.supplement_registry)!=supplement_hash):raise ValueError("Private inputs changed")
    if W["CAN"]["source_documents"]()!=docs or load(ROOT/"catalog.json")!=legacy:raise ValueError("Wholesale source changed during build")
    # Keep an external review package; no frontend, no upload, no publication.
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dual-private-",dir=out.parent) as tmp:
        package=Path(tmp)/"candidate";package.mkdir(mode=0o700)
        for k,v in compiled.items():write(package/"wholesale"/k,v)
        write(package/"canonical-wholesale.json",bundle)
        for k,v in shared_docs.items():write(package/"designer"/k,v)
        write(package/"private-review.json",{"schemaVersion":1,"kind":"two-catalog-review-only","sheet":sheet,"header":header,"rows":len(rows),"sourceSha256":source_hash,"rulesSha256":rules_hash,"mediaVerification":level,"galleryReferences":gallery_count,"wholesaleStats":stats,"wholesaleReview":report,"designerRepair":repair,"designerReview":dr,"sharedCatalog":shared_report,"supplementRegistrySha256":supplement_hash,"publicationReady":False})
        if out.exists():raise ValueError("Output already exists")
        package.rename(out)
    print(json.dumps({"wholesale":stats["matched"],"designer":len(dr["applied"]),"newCandidates":len(report["newCandidates"]),"titleSync":len(repair["titleSync"]),"articleBindings":len(repair["articleBindings"]),"galleryReferences":gallery_count,"mediaVerification":level,"publicationReady":False}))
if __name__=="__main__":main()
