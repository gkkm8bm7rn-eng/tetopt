#!/usr/bin/env python3
"""Exact owner-authorized grid correction, run only in a clean isolated checkout.
No image bytes, SKU prices, or unrelated catalog records are rewritten.
"""
import json, subprocess, sys
from copy import deepcopy
from catalog_policy import ROOT, POLICY, AUDIT, load, save, identity, revision, shard_revision, recount, blob
from catalog_articles import name_specs_digest, read_bindings

BASE="1ab6e993b19a5754835273ccd7420d723184eff1"
PRODUCTION="1d4f29b46afee1e5be03f8e84fba6c8aa2f33ae0"
MOVE=(351,352,353,354,361,355,356,360)
ALIASES={352:1800,353:1801,354:1801,361:1803,355:1802,375:373,393:391,286:1779,287:1780}
BINDINGS={1779:("25895",244,"e7c9a2b2d29610a9c243fa51375e43686f115a616f9740ed89c4b756b81600b1"),
          1780:("25967",245,"36474b458851b18f1512ede320c93798fb016f00ffe15c41851037619bb452c1")}

def main():
    ip=ROOT/"data/catalog-index.json"
    index, rules, ledger=load(ip),load(POLICY),load(AUDIT)
    shards={p.relative_to(ROOT/"data").as_posix():load(p) for p in (ROOT/"data/details").glob("*.json")}
    models={m["id"]:m for m in index["products"]}
    old=deepcopy(index)
    rows={int(r["sourceId"]):r for r in ledger["rows"]}
    variants={v["sourceId"]:(m,v,shards[m["detailShard"]]["products"][m["id"]]) for m in index["products"] for v in m["variants"]}
    full={sid:next(v for v in f["variants"] if v["sourceId"]==sid) for sid,(_,_,f) in variants.items()}
    prior_full=deepcopy(full)
    assert len(variants)==1461 and len(models)==610
    assert {v["sourceId"] for v in full.values() if "(мод.4724)" in v["name"] and variants[v["sourceId"]][0]["id"]=="model-126"}==set(MOVE)
    for sid in set(MOVE)|set(ALIASES)|set(ALIASES.values()):
        m,short,_=variants[sid];v=full[sid];r=rows[sid]
        assert r["identitySha256"]==identity(m,v,short.get("label")), sid
        assert r["galleryReview"]=="approved" and r["decision"]["status"]=="approved-cover"
        assert r["galleryPaths"]==v["images"] and all(blob(ROOT/p)==b for p,b in zip(r["galleryPaths"],r["galleryBlobs"])),sid
    for a,b in [(353,354),(375,373),(393,391)]:
        assert rows[a]["galleryBlobs"]==rows[b]["galleryBlobs"],(a,b)
    category_codes=load(ROOT/"data/category-assignments.json")["assignments"]
    for a,b in ALIASES.items():
        assert not full[a].get("article") and str(a) not in rules["aliases"]
        assert str(b) not in rules["aliases"] and not full[b].get("mediaReviewHold")
        assert full[a]["name"]==full[b]["name"]
        # Historical legacy labels differ ("Стулья" vs "Кресла и стулья");
        # authoritative category assignments must match.
        assert category_codes[str(a)]==category_codes[str(b)], (a,b)
    for a,b in [(352,1800),(353,1801),(361,1803),(286,1779),(287,1780)]:
        assert full[a]["specs"]==full[b]["specs"]
    assert "HLR56" in full[355]["specs"] and "HLR56" in full[1802]["specs"]
    old_model,new_model=models["model-126"],models["model-561"]
    old_shard,new_shard=old_model["detailShard"],new_model["detailShard"]
    old_detail=shards[old_shard]["products"][old_model["id"]]
    new_detail=shards[new_shard]["products"][new_model["id"]]
    for sid in MOVE:
        v=full[sid];short=variants[sid][1];r=rows[sid]
        old_model["variants"].remove(short);old_detail["variants"].remove(v)
        new_model["variants"].append(short);new_detail["variants"].append(v)
        rules["movedLinks"]["model-126/"+str(sid)]="model-561"
        r.update(productId=new_model["id"],name=new_model["name"],shard=new_shard,
                 identitySha256=identity(new_model,v,short.get("label")))
        r.setdefault("reviewHistory",[]).append({
            "reviewer":"ChatGPT, catalog grouping review 2026-12-05",
            "reason":"Original full product title identifies model 4724; correct card membership only.",
            "evidence":"Existing approved complete gallery retained byte-for-byte; all hashes verified from checkout; primary views visually compared, 354 identical to 353 by every gallery hash. No new media approval or gallery change.",
            "expectedRevision":v["mediaRevision"],"expectedIdentity":r["identitySha256"],
            "frames":[{"path":p,"gitBlobSha":b} for p,b in zip(r["galleryPaths"],r["galleryBlobs"])],
            "ownerDecision":True})
    for m in (old_model,new_model,old_detail,new_detail):
        m["variantCount"]=len(m["variants"])
    for shard in (old_shard,new_shard):
        doc=shards[shard];doc["mediaRevision"]=shard_revision(doc)
        for m in index["products"]:
            if m["detailShard"]==shard:m["detailMediaRevision"]=doc["mediaRevision"]
    rules["aliases"].update({str(k):v for k,v in ALIASES.items()})
    for mid in ("model-126","model-561","model-112"):
        rules["protectedGroups"][mid]=[v["sourceId"] for v in models[mid]["variants"]]
    # Do not destroy duplicate assets, descriptions, or history. Alias records
    # remain recoverable, while the storefront, links, cart and exports use canonical IDs.
    bindings=[]
    previous=read_bindings()
    for sid,(art,line,digest) in BINDINGS.items():
        m,short,_=variants[sid];v=full[sid];r=rows[sid]
        assert not v.get("article") and str(v["photoBankCode"])==art and str(sid) not in previous
        assert not any(str(x.get("article"))==art for x in full.values())
        assert name_specs_digest(v["name"],v["specs"])==digest
        before=r["identitySha256"]
        v["article"]=short["article"]=art
        v["supplierName"]=short["supplierName"]=v["name"]  # Exact title from the confirmed worksheet row
        r["article"]=art;r["identitySha256"]=identity(m,v,short.get("label"))
        bindings.append({"sourceId":str(sid),"article":art,"modelId":m["id"],"shard":m["detailShard"],
            "oldIdentity":before,"newIdentity":r["identitySha256"],"source":"d","sourceRow":line,
            "normalizedNameSpecsSha256":digest,"sourceHashPrefix":digest[:16],"mediaRevision":v["mediaRevision"]})
    evidence={"schemaVersion":1,"baseCommit":BASE,"checkedOn":"2026-12-05",
        "method":"Exact December Excel article/name/specs and existing exact photobank code; duplicate primary photographs visually compared.",
        "sources":{"d":{"file":"Прайс_01.12.2026_ручная_проверка.xlsx","sha256":"9842daedecaf089361b2e49b134d80cd0a479f3388c8b5b086b7cc495c6d5ffc",
        "sheet":"Worksheet","date":"2026-12-01","articleColumn":"B","nameColumn":"C","specsColumn":"D"}},"bindings":bindings,"unresolvedConflicts":[]}
    for sid,v in full.items():
        expected=deepcopy(prior_full[sid])
        if sid in BINDINGS:
            expected["article"]=BINDINGS[sid][0]
            expected["supplierName"]=expected["name"]
        assert v==expected, sid
    assert [m["id"] for m in index["products"]]==[m["id"] for m in old["products"]]
    recount(index,ledger,rules)
    assert len(index["products"])==610 and index["stats"]["variants"]==1461
    assert len(new_model["variants"])==12 and len(old_model["variants"])==19
    assert len([v for v in new_model["variants"] if str(v["sourceId"]) not in rules["aliases"]])==7
    assert len([v for v in old_model["variants"] if str(v["sourceId"]) not in rules["aliases"]])==17
    save(ip,index);save(POLICY,rules);save(AUDIT,ledger)
    for shard in (old_shard,new_shard,"details/005.json"):
        save(ROOT/"data"/shard,shards[shard])
    save(ROOT/"audits/article-bindings-2026-12-05-dublin.json",evidence)
    # Regenerate cumulative exact protected transition, anchored to unchanged main.
    plan_path=ROOT/"audits/structural-transitions"/(PRODUCTION+".json")
    old_plan=load(plan_path)
    draft=json.loads(subprocess.check_output([sys.executable,str(ROOT/"scripts/check-catalog-transition.py"),PRODUCTION,"--propose"],cwd=ROOT))
    draft["reason"]=old_plan["reason"]+"; Breeze exact title regroup, seven confirmed duplicate Breeze aliases, two Dublin duplicates and two verified Dublin article bindings; no prices or assets changed."
    draft["ownerDecisionRef"]=old_plan["ownerDecisionRef"]+"; 2026-12-05 owner directed cleanup of existing grid and duplicate records before adding new items."
    save(plan_path,draft)
    subprocess.run([sys.executable,str(ROOT/"scripts/build-release.py"),"2026-12-05-grid"],cwd=ROOT,check=True)
    print(json.dumps({"moved":len(MOVE),"aliasesAdded":len(ALIASES),"articlesBound":len(bindings),
                      "models":index["stats"]["models"],"internalVariants":index["stats"]["variants"],
                      "visibleVariants":ledger["visibleVariants"],"galleryReferences":ledger["currentGalleryReferences"]}))
if __name__=="__main__":
    main()
