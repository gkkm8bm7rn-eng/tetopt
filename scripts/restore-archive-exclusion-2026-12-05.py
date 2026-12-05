#!/usr/bin/env python3
"""Restore the permanent wholesale import exclusion of previously archived 15068."""
import json,subprocess,sys
from catalog_policy import ROOT,POLICY,load,save
BASE="1d4f29b46afee1e5be03f8e84fba6c8aa2f33ae0"
ARTICLE="15068"
def main():
    policy=load(POLICY); index=load(ROOT/"data/catalog-index.json")
    assert ARTICLE not in policy["excludedArticles"]
    assert all(str(v.get("article"))!=ARTICLE and v["sourceId"]!=1420 for m in index["products"] for v in m["variants"])
    old=load(ROOT/"catalog.json")
    historical=[v for m in old["products"] for v in m["variants"] if v["sourceId"]==1420]
    assert len(historical)==1 and "3м7-147" in historical[0]["specs"]
    policy["excludedArticles"].append(ARTICLE)
    save(POLICY,policy)
    planpath=ROOT/"audits/structural-transitions"/(BASE+".json")
    oldplan=load(planpath)
    draft=json.loads(subprocess.check_output([sys.executable,str(ROOT/"scripts/check-catalog-transition.py"),BASE,"--propose"],cwd=ROOT))
    draft["reason"]=oldplan["reason"]+"; preserve previously archived wholesale article 15068 as an import exclusion; no active SKU or photo change."
    draft["ownerDecisionRef"]=oldplan["ownerDecisionRef"]+"; 2026-11-28 owner archive decision for 15068, reconfirmed in December import audit."
    save(planpath,draft)
    subprocess.run([sys.executable,str(ROOT/"scripts/build-release.py"),"2026-12-05-archive-guard"],cwd=ROOT,check=True)
    print("PASS: previously archived wholesale article 15068 cannot become a new candidate.")
if __name__=="__main__":main()
