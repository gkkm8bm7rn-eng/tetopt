#!/usr/bin/env python3
"""Owner-approved single-SKU Fluffy split; isolated candidate only."""
import json, subprocess, sys
from copy import deepcopy
from catalog_policy import ROOT, POLICY, AUDIT, load, save, identity, blob, shard_revision, recount
BASE="801436b5b7739a9016195681acb3ce9946e9b233"
PRODUCTION="1d4f29b46afee1e5be03f8e84fba6c8aa2f33ae0"
OLD="model-113"
NEW="model-113a"
SID=20009
SHARD="details/003.json"
TITLE="Кресло Флаффи/Fluffy — опора Д40, четыре ножки"

def main():
    ip=ROOT/"data/catalog-index.json"
    dp=ROOT/"data"/SHARD
    index,detail,rules,ledger=map(load,(ip,dp,POLICY,AUDIT))
    before=deepcopy(index)
    old=next(m for m in index["products"] if m["id"]==OLD)
    assert not any(m["id"]==NEW for m in index["products"]) and NEW not in detail["products"]
    assert len(old["variants"])==9 and old["detailShard"]==SHARD
    oldfull=detail["products"][OLD]
    short=next(v for v in old["variants"] if v["sourceId"]==SID)
    full=next(v for v in oldfull["variants"] if v["sourceId"]==SID)
    row=next(r for r in ledger["rows"] if int(r["sourceId"])==SID)
    assert short["article"]==full["article"]=="25973"
    assert short["specs"]==full["specs"]=="опора Д40, вельвет, серый"
    assert short["isNew"] is True and full["isNew"] is True
    assert row["identitySha256"]==identity(old,full,short["label"])
    assert row["galleryReview"]=="approved" and row["decision"]["status"]=="approved-cover"
    assert row["galleryPaths"]==full["images"] and all(blob(ROOT/p)==b for p,b in zip(row["galleryPaths"],row["galleryBlobs"]))
    assert all(v["specs"].startswith("опора 360") for v in old["variants"] if v["sourceId"]!=SID)
    assert str(SID) not in rules["aliases"] and "model-113/20009" not in rules["movedLinks"]
    new=deepcopy(old); new.update(id=NEW,name=TITLE,variantCount=1,variants=[short])
    newfull=deepcopy(oldfull); newfull.update(id=NEW,name=TITLE,variantCount=1,variants=[full])
    old["variants"].remove(short); oldfull["variants"].remove(full)
    old["variantCount"]=oldfull["variantCount"]=8
    index["products"].insert(index["products"].index(old)+1,new)
    detail["products"][NEW]=newfull
    rules["movedLinks"]["model-113/20009"]=NEW
    for m in (old,new):
        rules["protectedGroups"][m["id"]]=[v["sourceId"] for v in m["variants"]]
    row.update(productId=NEW,name=TITLE,identitySha256=identity(new,full,short["label"]))
    row.setdefault("reviewHistory",[]).append({
        "reviewer":"ChatGPT, owner-directed grouping 2026-12-05",
        "reason":"Separate only non-swivel D40 four-leg variant 25973; retain all eight swivel variants together.",
        "evidence":"Owner supplied live product screenshot showing four legs and exact SKU; explicit grouping decision 2026-12-05. Existing approved gallery retained byte-for-byte; all six hashes checked. No new visual approval.",
        "expectedRevision":full["mediaRevision"],"expectedIdentity":row["identitySha256"],
        "frames":[{"path":p,"gitBlobSha":b} for p,b in zip(row["galleryPaths"],row["galleryBlobs"])],
        "ownerDecision":True})
    detail["mediaRevision"]=shard_revision(detail)
    for m in index["products"]:
        if m["detailShard"]==SHARD: m["detailMediaRevision"]=detail["mediaRevision"]
    recount(index,ledger,rules)
    assert index["stats"]["models"]==before["stats"]["models"]+1
    assert index["stats"]["variants"]==before["stats"]["variants"]
    assert {v["sourceId"]:v for m in before["products"] for v in m["variants"]}=={v["sourceId"]:v for m in index["products"] for v in m["variants"]}
    for m in before["products"]:
        if m["id"]!=OLD:
            assert m==next(n for n in index["products"] if n["id"]==m["id"])
    save(ip,index);save(dp,detail);save(POLICY,rules);save(AUDIT,ledger)
    planpath=ROOT/"audits/structural-transitions"/(PRODUCTION+".json")
    oldplan=load(planpath)
    draft=json.loads(subprocess.check_output([sys.executable,str(ROOT/"scripts/check-catalog-transition.py"),PRODUCTION,"--propose"],cwd=ROOT))
    draft["reason"]=oldplan["reason"]+"; split only Fluffy 25973 non-swivel D40, preserve swivel group and all SKU data."
    draft["ownerDecisionRef"]=oldplan["ownerDecisionRef"]+"; 2026-12-05 owner screenshot and explicit instruction to separate only 25973, retain other Fluffy groups."
    save(planpath,draft)
    subprocess.run([sys.executable,str(ROOT/"scripts/build-release.py"),"2026-12-05-fluffy"],cwd=ROOT,check=True)
    print(json.dumps({"moved":SID,"models":index["stats"]["models"],"variants":index["stats"]["variants"],"visible":ledger["visibleVariants"]}))
if __name__=="__main__":
    main()
