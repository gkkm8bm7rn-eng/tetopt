#!/usr/bin/env python3
"""Project identical visible product structure from TETOpt into FORMA.
Only commercial price fields come from the designer price candidate.
Never alter either checkout, publish, or copy private supplier prices.
"""
import argparse, copy, json, os, re, tempfile
from pathlib import Path, PurePosixPath
from collections import defaultdict

MODEL={"id","name","category","collection","variantCount","detailShard","detailMediaRevision"}
VARIANT={"sourceId","name","category","collection","specs","label","axes","article",
         "supplierName","isNew","availability","primaryImage","images","mediaRevision","galleryVisuallyReviewed"}
PRICE={"retailPrice","designerPrice","designerDiscountPercent"}
def load(p):return json.loads(p.read_text(encoding="utf-8"))
def norm(s):return " ".join(str(s or "").casefold().replace("ё","е").split())
def pick(d,keys):return {k:copy.deepcopy(v) for k,v in d.items() if k in keys}
def identity(a,b):
    if not norm(a.get("specs")) or norm(a["specs"])!=norm(b.get("specs")):return False
    if a.get("article") and b.get("article") and str(a["article"])!=str(b["article"]):return False
    if a.get("supplierName") and b.get("supplierName") and norm(a["supplierName"])!=norm(b["supplierName"]):return False
    return True
def prices(v):
    r,p=v.get("retailPrice"),v.get("designerPrice")
    if type(r) is not int or type(p) is not int or not 0<p<=r:
        raise ValueError("Designer price needs review for "+str(v["sourceId"]))
    return {"retailPrice":r,"designerPrice":p,"designerDiscountPercent":(200*(r-p)+r)//(2*r)}
def flatten(index):
    rows={}
    for m in index["products"]:
        if m["variantCount"]!=len(m["variants"]):raise ValueError("Stale model count")
        for v in m["variants"]:
            sid=str(v["sourceId"])
            if sid in rows:raise ValueError("Duplicate execution")
            rows[sid]=(m,v)
    return rows
def projection(wi,wd,policy,cats,di):
    wr,dr=flatten(wi),flatten(di)
    hidden=set(policy["aliases"])
    excluded=set(map(str,policy["removedSourceIds"]+policy["retiredDuplicates"]))
    out=[];details={};moves=[];assets=set();visible=set();old_links={}
    for m in wi["products"]:
        mid=m["id"];shard=m["detailShard"]
        f=wd[shard]["products"][mid]
        if f["name"]!=m["name"] or f["variantCount"]!=len(f["variants"]):raise ValueError("Stale shared detail")
        full={str(v["sourceId"]):v for v in f["variants"]}
        if len(full)!=len(f["variants"]) or set(full)!={str(v["sourceId"]) for v in m["variants"]}:raise ValueError("Detail membership mismatch")
        pm=pick(m,MODEL);pf=pick(f,MODEL);pm["variants"]=[];pf["variants"]=[]
        for v in m["variants"]:
            sid=str(v["sourceId"]);fv=full[sid]
            if sid in hidden or v.get("mediaReviewHold"):continue
            if sid in excluded or mid in policy["removedModels"] or str(v.get("article")) in policy["excludedArticles"]:
                raise ValueError("Excluded execution visible in master "+sid)
            if sid not in dr:raise ValueError("Missing designer price for "+sid)
            dm,dv=dr[sid]
            if not identity(v,dv) or not identity(v,fv) or v["primaryImage"]!=fv["primaryImage"]:
                raise ValueError("Unconfirmed shared identity "+sid)
            p=prices(dv);pv=pick(v,VARIANT);df=pick(fv,VARIANT)
            pv.update(p);df.update(p)
            if not df.get("images") or df["images"][0]!=pv["primaryImage"]:raise ValueError("Invalid master gallery "+sid)
            for path in df["images"]:
                if not isinstance(path,str) or not path.startswith("assets/products/"+sid+"/") or ".." in PurePosixPath(path).parts or not re.fullmatch(r"assets/products/[A-Za-z0-9._/-]+",path):
                    raise ValueError("Foreign or unsafe master gallery "+sid)
                assets.add(path)
            pm["variants"].append(pv);pf["variants"].append(df);visible.add(sid)
            if dm["id"]!=mid:
                moves.append({"sourceId":int(sid),"from":dm["id"],"to":mid})
                old_links[dm["id"]+"/"+sid]=mid
        if not pm["variants"]:continue
        pm["variantCount"]=pf["variantCount"]=len(pm["variants"])
        # Detail order follows the shared index, not historical designer grouping.
        out.append(pm)
        details.setdefault(shard,{"schemaVersion":wd[shard].get("schemaVersion",1),"products":{},
                                  "mediaRevision":wd[shard].get("mediaRevision")})["products"][mid]=pf
    if visible!={sid for sid,(_,v) in wr.items() if sid not in hidden and not v.get("mediaReviewHold")}:
        raise ValueError("Unexpected shared assortment difference")
    stats=pick(wi["stats"],{"pageSize"});stats.update(models=len(out),variants=len(visible),
        dualAxisVariants=sum(bool(v.get("axes",{}).get("soft") and v.get("axes",{}).get("hard")) for m in out for v in m["variants"]))
    idx={"schemaVersion":wi["schemaVersion"],"stats":stats,"products":out}
    categories=pick(cats,{"schemaVersion","categoryLabels","assignments"})
    categories["assignments"]={sid:v for sid,v in categories["assignments"].items() if sid in visible}
    redirects={**policy["movedLinks"],**old_links}
    # Preserve old explicit execution links; aliases must point to a visible SKU.
    aliases={k:v for k,v in policy["aliases"].items() if str(v) in visible}
    report={"schemaVersion":1,"models":len(out),"visibleExecutions":len(visible),"moves":moves,
            "designerRecordsNotInVisibleMaster":sorted(set(dr)-visible,key=int),
            "assetPaths":sorted(assets),"publicationReady":False}
    public={"data/catalog-index.json":idx,"data/category-assignments.json":categories,
            "data/catalog-routing.json":{"schemaVersion":1,"movedLinks":redirects,"aliases":aliases},
            **{"data/"+k:v for k,v in details.items()}}
    for doc in public.values():
        def check(v):
            if isinstance(v,dict):
                if "wholesalePrice" in v or any(k.startswith("photoBank") for k in v):raise ValueError("Private source field")
                for x in v.values():check(x)
            elif isinstance(v,list):
                for x in v:check(x)
        check(doc)
    return public,report
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--master",type=Path,required=True)
    p.add_argument("--designer",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();master=a.master.resolve();designer=a.designer.resolve();out=a.output.resolve()
    if out.exists() or any(out==q or q in out.parents for q in (master,designer)):p.error("Use a new private output outside source checkouts")
    wi=load(master/"data/catalog-index.json");di=load(designer/"data/catalog-index.json")
    wd={x.relative_to(master/"data").as_posix():load(x) for x in (master/"data/details").glob("*.json")}
    public,report=projection(wi,wd,load(master/"data/catalog-policy.json"),load(master/"data/category-assignments.json"),di)
    # Assert identical visible structural projection independently of the builder.
    policy=load(master/"data/catalog-policy.json")
    expected=[(m["id"],m["name"],[v["sourceId"] for v in m["variants"] if str(v["sourceId"]) not in policy["aliases"] and not v.get("mediaReviewHold")]) for m in wi["products"]]
    actual=[(m["id"],m["name"],[v["sourceId"] for v in m["variants"]]) for m in public["data/catalog-index.json"]["products"]]
    assert actual==[m for m in expected if m[2]]
    assert projection(wi,wd,policy,load(master/"data/category-assignments.json"),public["data/catalog-index.json"])[0]==public, "Projection must be idempotent"
    for path in report["assetPaths"]:
        if not (master/path).is_file():raise ValueError("Master image absent "+path)
    os.umask(0o077);out.mkdir(mode=0o700,parents=True)
    for path,doc in public.items():
        dest=out/"public"/path;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (out/"private-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items()}))
if __name__=="__main__":main()
