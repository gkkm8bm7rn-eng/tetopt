#!/usr/bin/env python3
"""Build a designer CLIENT-DATA candidate; never copy raw wholesale prices.
Sources and review report remain private. This is not a full website release.
Snapshot mode verifies Git object metadata, not media bytes.
"""
import argparse, json, os, re, tempfile
from pathlib import Path, PurePosixPath
from collections import Counter

MODEL_KEYS={"id","name","category","collection","variantCount","detailShard"}
VARIANT_KEYS={"sourceId","name","category","collection","specs","label","axes",
              "article","supplierName","isNew","availability","primaryImage","images"}
STATS_KEYS={"models","variants","pageSize","dualAxisVariants"}
PRICE_KEYS={"retailPrice","designerPrice","designerDiscountPercent"}
REMOTE_PREFIX="https://gkkm8bm7rn-eng.github.io/tetopt/"
PRIVATE_KEYS={"wholesalePrice","photoBankSource","photoBankCode","photoBankEnrichedAt",
              "photoBankImageCount","primaryImageManifest","primaryImageSourceId",
              "primaryImageVerified","primaryImageStatus","groupingDecision",
              "primaryImageAudit","reviewHistory","provenance","supplierPrice",
              "wholesaleRegularFactor","wholesalePromoFactor","designerRegularFactor","designerPromoFactor"}
def load(p):
    return json.loads(p.read_text(encoding="utf-8"))
def tree(path):
    out={}
    for line in path.read_text().splitlines():
        meta,name=line.split("\t",1); mode,kind,digest=meta.split()
        if kind!="blob" or not re.fullmatch(r"[a-f0-9]{40}",digest) or name in out:
            raise ValueError("Invalid asset tree")
        out[name]=digest
    return out
def pick(d,keys):
    return {k:v for k,v in d.items() if k in keys}
def verify_public(value):
    if isinstance(value,dict):
        if PRIVATE_KEYS.intersection(value):
            raise ValueError("Private fields in public projection")
        for v in value.values():verify_public(v)
    elif isinstance(value,list):
        for v in value:verify_public(v)
    elif isinstance(value,str):
        if re.search(r"https?://",value,re.I):
            raise ValueError("External URL in public data; manual review required")

def project(index,details,categories,designer_tree,wholesale_tree):
    copies={}; discounts=[]; unknown=[]; detail_sync=[]; refs=0
    def media(path):
        nonlocal refs
        if not isinstance(path,str) or not path:raise ValueError("Missing gallery path")
        remote=path.startswith(REMOTE_PREFIX)
        target=path[len(REMOTE_PREFIX):] if remote else path
        pp=PurePosixPath(target)
        if not target.startswith("assets/products/") or pp.is_absolute() or ".." in pp.parts or "\\" in target or not re.fullmatch(r"assets/products/[A-Za-z0-9._/-]+",target):
            raise ValueError("Unapproved media path: "+path)
        if remote:
            digest=wholesale_tree.get(target)
            if not digest or (target in designer_tree and designer_tree[target]!=digest):
                raise ValueError("Missing or colliding exact source image: "+target)
            if target not in designer_tree:copies[target]=digest
        elif target not in designer_tree:raise ValueError("Missing designer image: "+target)
        refs+=1
        return target
    def prices(v):
        retail,final=v.get("retailPrice"),v.get("designerPrice")
        sid=v["sourceId"]
        if type(retail) is not int or retail<0:raise ValueError("Invalid retail price")
        if retail==0 and final in (None,0):
            unknown.append(sid);return dict(retailPrice=0,designerPrice=None,designerDiscountPercent=None)
        if type(final) is not int or not 0<final<=retail:raise ValueError("Unverified designer price: "+str(sid))
        pct=(200*(retail-final)+retail)//(2*retail)
        if pct!=v.get("designerDiscountPercent"):discounts.append(sid)
        return dict(retailPrice=retail,designerPrice=final,designerDiscountPercent=pct)
    def variant(v,p):
        result=pick(v,VARIANT_KEYS)
        result.update(p)
        result["primaryImage"]=media(v["primaryImage"])
        if "images" in v:
            result["images"]=[media(x) for x in v["images"]]
        return result
    expected={}; products=[]; full_docs={k:{**pick(v,{"schemaVersion"}),"products":{}} for k,v in details.items()}
    seen=set()
    for model in index["products"]:
        mid=model["id"]; shard=model["detailShard"]
        if mid in expected:raise ValueError("Duplicate model")
        expected[mid]=shard; fm=details[shard]["products"][mid]
        if fm["id"]!=mid or fm["name"]!=model["name"] or model["variantCount"]!=len(model["variants"]) or fm["variantCount"]!=len(fm["variants"]):
            raise ValueError("Stale model metadata: "+mid)
        by_id={v["sourceId"]:v for v in fm["variants"]}
        if len(by_id)!=len(fm["variants"]) or set(by_id)!={v["sourceId"] for v in model["variants"]}:
            raise ValueError("Variant membership mismatch")
        pm=pick(model,MODEL_KEYS);pm["variants"]=[]
        pf=pick(fm,MODEL_KEYS);pf["variants"]=[]
        for v in model["variants"]:
            sid=v["sourceId"]; f=by_id[sid]
            if sid in seen:raise ValueError("Duplicate source ID")
            seen.add(sid)
            p=prices(v)
            if any(f.get(k)!=p[k] for k in PRICE_KEYS):detail_sync.append(sid)
            pv=variant(v,p); df=variant(f,p)
            if pv["primaryImage"]!=df["primaryImage"]:
                raise ValueError("Index and detail primary image differ: "+str(sid))
            pm["variants"].append(pv);pf["variants"].append(df)
        products.append(pm)
        # Preserve full detail order separately; the index is authoritative for
        # displayed commercial values, never for image or variant ordering.
        full_by_id={v["sourceId"]:v for v in pf["variants"]}
        pf["variants"]=[full_by_id[v["sourceId"]] for v in fm["variants"]]
        full_docs[shard]["products"][mid]=pf
    if {(k,mid) for k,d in details.items() for mid in d["products"]}!={(k,mid) for mid,k in expected.items()}:
        raise ValueError("Unmatched full detail models")
    public={"data/catalog-index.json":{"schemaVersion":index["schemaVersion"],"stats":pick(index["stats"],STATS_KEYS),"products":products},
            "data/category-assignments.json":pick(categories,{"schemaVersion","categoryLabels","assignments"}),
            **{"data/"+k:v for k,v in full_docs.items()}}
    for doc in public.values():verify_public(doc)
    report={"schemaVersion":1,"kind":"designer-client-data-review","models":len(products),"variants":len(seen),
            "mediaReferencesChecked":refs,"requiredExactMediaCopies":[{"path":p,"gitBlobSha":h} for p,h in sorted(copies.items())],
            "actualDiscountCorrected":discounts,"unknownPriceRetained":unknown,"detailPriceSynchronized":detail_sync,
            "sourcePricesOrPhotosModified":False,"publicationReady":False,
            "mediaVerification":"Git tree metadata only; copy and verify exact image bytes before deploying"}
    return public,report

def self_test():
    v={"sourceId":1,"specs":"red","primaryImage":"assets/products/1/00.webp",
       "wholesalePrice":40,"retailPrice":100,"designerPrice":80,"designerDiscountPercent":15,
       "photoBankSource":"https://example.com/private"}
    m={"id":"m","name":"Chair","category":"chairs","collection":"","variantCount":1,"detailShard":"details/001.json","variants":[v]}
    f={**m,"variants":[{**v,"images":[v["primaryImage"]]}]}
    i={"schemaVersion":4,"stats":{"models":1,"variants":1},"products":[m]}
    ds={"details/001.json":{"schemaVersion":1,"products":{"m":f}}}
    docs,r=project(i,ds,{"schemaVersion":1,"assignments":{"1":["1"]}},{"assets/products/1/00.webp":"0"*40},{})
    p=docs["data/catalog-index.json"]["products"][0]["variants"][0]
    assert p["designerPrice"]==80 and p["retailPrice"]==100 and p["designerDiscountPercent"]==20
    assert "wholesalePrice" not in p and "photoBankSource" not in p and r["actualDiscountCorrected"]==[1]
    assert v["wholesalePrice"]==40 and v["designerDiscountPercent"]==15
    ds["details/001.json"].pop("schemaVersion")
    docs,_=project(i,ds,{},{"assets/products/1/00.webp":"0"*40},{})
    assert "schemaVersion" not in docs["data/details/001.json"]
    v["designerPrice"]=100
    docs,r=project(i,ds,{},{"assets/products/1/00.webp":"0"*40},{})
    assert docs["data/catalog-index.json"]["products"][0]["variants"][0]["designerDiscountPercent"]==0
    try:verify_public({"nested":{"wholesalePrice":123}})
    except ValueError:pass
    else:raise AssertionError("Private field escaped")
    print("PASS: client data allowlist, actual discount, private fields blocked, source untouched")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--candidate",type=Path);p.add_argument("--designer-root",type=Path)
    p.add_argument("--wholesale-root",type=Path);p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    if not all((a.candidate,a.designer_root,a.wholesale_root,a.output)):p.error("Supply all four paths")
    roots=[x.resolve() for x in (a.candidate,a.designer_root,a.wholesale_root)];out=a.output.resolve()
    if out.exists() or any(out==q or q in out.parents for q in roots):p.error("Use a new private output outside all source directories")
    os.umask(0o077)
    data=roots[0]/"data"
    index=load(data/"catalog-index.json")
    details={x.relative_to(data).as_posix():load(x) for x in (data/"details").glob("*.json")}
    docs,report=project(index,details,load(roots[1]/"data/category-assignments.json"),
        tree(roots[1]/"asset-git-tree.tsv"),tree(roots[2]/"asset-git-tree.tsv"))
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="designer-client-",dir=out.parent) as tmp:
        package=Path(tmp)/"candidate";package.mkdir(mode=0o700)
        for k,v in docs.items():
            f=package/"public"/k;f.parent.mkdir(parents=True,exist_ok=True)
            f.write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (package/"private-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        package.rename(out)
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items()}))
if __name__=="__main__":main()
