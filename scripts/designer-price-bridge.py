#!/usr/bin/env python3
"""Private channel bridge: apply a verified wholesale-derived price delta to the
actual designer index and detail shards, not a replacement assortment.
No network, no writes to either site; unknown identities are held for review.
"""
import argparse, copy, json, re, unicodedata, uuid
from collections import defaultdict
from pathlib import Path
NS=uuid.uuid5(uuid.NAMESPACE_URL,"forma-home-designer-catalog-v1")
def public_id(sid):
    return str(uuid.uuid5(NS,"variant:"+str(sid)))
def norm(s):
    return " ".join(unicodedata.normalize("NFKC",str(s or "")).lower().replace("ё","е").split())
def identity(v):
    return (str(v.get("article") or ""),norm(v.get("supplierName")),norm(v.get("specs")))
def rows(index):
    result={}
    for m in index["products"]:
        if m["variantCount"]!=len(m["variants"]):
            raise ValueError("Stale variant count")
        for v in m["variants"]:
            sid=str(v["sourceId"])
            if sid in result: raise ValueError("Duplicate source ID")
            result[sid]=(m,v)
    return result
def by_article(rs):
    out=defaultdict(list)
    for sid,(_,v) in rs.items():
        if v.get("article"): out[str(v["article"])].append(sid)
    return out
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))
def bridge(source,designer,shards,delta):
    if delta.get("schemaVersion")!=1 or delta.get("kind")!="designer-price-delta" or delta.get("completeCatalog") is not False:
        raise ValueError("Unexpected delta format")
    source_rows=rows(source); target_rows=rows(designer)
    source_articles=by_article(source_rows); target_articles=by_article(target_rows)
    uuid_map={public_id(sid):sid for sid in source_rows}
    if set(delta["prices"])-set(uuid_map): raise ValueError("Delta contains unknown public ID")
    candidate=copy.deepcopy(designer); out=copy.deepcopy(shards)
    targets=rows(candidate)
    details={}
    for sid,(m,v) in targets.items():
        d=out[m["detailShard"]]["products"][m["id"]]
        if d["id"]!=m["id"] or d["name"]!=m["name"] or d["variantCount"]!=len(d["variants"]):
            raise ValueError("Stale designer details")
        matches=[w for w in d["variants"] if str(w["sourceId"])==sid]
        if len(matches)!=1: raise ValueError("Missing or repeated designer detail")
        details[sid]=matches[0]
    for path,shard in out.items():
        expected={m["id"] for m in candidate["products"] if m["detailShard"]==path}
        if set(shard["products"])!=expected: raise ValueError("Unmatched designer detail models")
    applied=[]; held=[]
    for pid,p in sorted(delta["prices"].items()):
        sid=uuid_map[pid]; _,sv=source_rows[sid]
        if set(p)!={"price","referenceRetail","discountNumerator","discountDenominator"} or any(type(x) is not int for x in p.values()):
            raise ValueError("Malformed price delta")
        price,retail=p["price"],p["referenceRetail"]
        if not (0<price<retail==p["discountDenominator"] and retail-price==p["discountNumerator"]):
            raise ValueError("Inconsistent discount")
        ident=identity(sv); art=ident[0]
        if not all(ident) or source_articles[art]!=[sid] or target_articles.get(art)!=[sid]:
            held.append({"sourceId":sid,"reason":"missing, non-unique or different-ID article"}); continue
        _,tv=targets[sid]; dv=details[sid]
        if identity(tv)!=ident or identity(dv)!=ident:
            held.append({"sourceId":sid,"reason":"name/spec identity mismatch"}); continue
        if any(tv.get(k)!=dv.get(k) for k in ("retailPrice","designerPrice","designerDiscountPercent")):
            held.append({"sourceId":sid,"reason":"existing price mismatch index/detail"}); continue
        # Round displayed integer percent half up, never recompute the final price.
        fields={"retailPrice":retail,"designerPrice":price,"designerDiscountPercent":(200*(retail-price)+retail)//(2*retail)}
        tv.update(fields);dv.update(fields)
        applied.append(sid)
    # Independent invariant: strip only the three allowed commercial fields on
    # precisely the accepted IDs. Everything else must round-trip exactly.
    def scrub(index,details_docs):
        index=copy.deepcopy(index);details_docs=copy.deepcopy(details_docs)
        for sid,(m,v) in rows(index).items():
            if sid in applied:
                d=next(x for x in details_docs[m["detailShard"]]["products"][m["id"]]["variants"] if str(x["sourceId"])==sid)
                for k in ("retailPrice","designerPrice","designerDiscountPercent"):
                    v.pop(k,None);d.pop(k,None)
        return index,details_docs
    if scrub(designer,shards)!=scrub(candidate,out): raise ValueError("Unapproved designer changes")
    return candidate,out,{"applied":applied,"held":held,"preserved":len(target_rows)-len(applied)}

def self_test():
    v={"sourceId":1,"article":"A","supplierName":"Chair","specs":"red","retailPrice":100,"designerPrice":90,"designerDiscountPercent":10,"isNew":True,"images":["x"]}
    extra=dict(v,sourceId=2,article="B",specs="blue")
    m={"id":"m","name":"Chair","detailShard":"details/001.json","variantCount":2,"variants":[v,extra]}
    designer={"products":[m]}; shards={"details/001.json":{"products":{"m":copy.deepcopy(m)}}}
    source=copy.deepcopy(designer)
    delta={"schemaVersion":1,"kind":"designer-price-delta","completeCatalog":False,"prices":{public_id(1):{"price":80,"referenceRetail":100,"discountNumerator":20,"discountDenominator":100}}}
    a,b,r=bridge(source,designer,shards,delta)
    assert r=={"applied":["1"],"held":[],"preserved":1}
    assert a["products"][0]["variants"][0]["designerPrice"]==80
    assert a["products"][0]["variants"][1]==extra
    assert bridge(source,a,b,delta)[:2]==(a,b)
    bad=copy.deepcopy(source);bad["products"][0]["variants"][0]["specs"]="green"
    assert not bridge(bad,designer,shards,delta)[2]["applied"]
    print("PASS: exact identity, isolated three-field update, independent preservation, repeat import, conflict hold")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-test",action="store_true")
    p.add_argument("--source-index",type=Path);p.add_argument("--designer-root",type=Path)
    p.add_argument("--delta",type=Path);p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.self_test: self_test();return
    if not all((a.source_index,a.designer_root,a.delta,a.output)): p.error("all four paths required")
    root=a.designer_root.resolve(); dest=a.output.resolve()
    if dest.exists() or dest==root or root in dest.parents: p.error("new output outside designer checkout required")
    designer=load(root/"data/catalog-index.json")
    shards={x.relative_to(root/"data").as_posix():load(x) for x in (root/"data/details").glob("*.json")}
    source=load(a.source_index);delta=load(a.delta)
    index,docs,report=bridge(source,designer,shards,delta)
    if bridge(source,index,docs,delta)[:2]!=(index,docs): raise ValueError("Non-idempotent bridge")
    # Explicitly private partial candidate, not a deployable complete site.
    dest.mkdir(parents=True)
    for path,doc in {"data/catalog-index.json":index,**{"data/"+k:v for k,v in docs.items()},"private-bridge-report.json":report}.items():
        target=dest/path;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"applied":len(report["applied"]),"held":len(report["held"]),"preserved":report["preserved"]}))
if __name__=="__main__":main()
