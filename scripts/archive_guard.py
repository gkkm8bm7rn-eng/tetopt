#!/usr/bin/env python3
"""Derive channel-specific import holds from preserved archive records.
Never delete an active item, restore an archived item, or publish source data.
"""
import json,re,tempfile
from pathlib import Path

def norm(value):
    return " ".join(str(value or "").casefold().replace("ё","е").split())

def article(value):
    s=str(value or "").strip()
    if re.fullmatch(r"[0-9]+(?:\.0+)?",s) and int(s.split(".")[0])>0:
        return s.split(".")[0]
    return None

def archive_inventory(root):
    folder=Path(root)/"data/archive"
    if not folder.is_dir():
        raise ValueError("Missing channel archive directory: "+str(folder))
    codes={}; identities={}
    def add(target,key,path):
        target.setdefault(key,set()).add(path.name)
    def walk(v,path):
        if isinstance(v,dict):
            if "sourceId" in v and ("specs" in v or "article" in v):
                for key in ("article","photoBankCode"):
                    a=article(v.get(key))
                    if a:add(codes,a,path)
                s=norm(v.get("specs"))
                if s:
                    for name in (v.get("supplierName"),v.get("name")):
                        if norm(name):add(identities,(norm(name),s),path)
            for x in v.values():
                if isinstance(x,(dict,list)):walk(x,path)
        elif isinstance(v,list):
            for x in v:walk(x,path)
    for path in sorted(folder.glob("*.json")):
        doc=json.loads(path.read_text(encoding="utf-8"))
        if doc.get("status")!="archived":
            raise ValueError("Unknown archive status: "+path.name)
        for v in doc.get("articles",[]):
            a=article(v)
            if a:add(codes,a,path)
        walk(doc,path)
    return codes,identities

def apply_archive_guards(pricing,rows,wholesale_root=None,designer_root=None):
    """Add exact article/code or exact title/spec holds to independent channels.
    These are import-only exclusions; existing visible records and prices stay
    unchanged. Restoration requires explicit owner review of archive evidence.
    """
    result=dict(pricing); report={}
    for channel,root in (("wholesale",wholesale_root),("designer",designer_root)):
        if root is None:continue
        codes,identities=archive_inventory(root)
        key=channel+"ExcludedArticles"
        excluded=set(map(str,pricing[key]))
        matches=[]
        for r in rows:
            a=article(r.get("article"))
            if not a:continue
            sources=codes.get(a,set())|identities.get((norm(r.get("name")),norm(r.get("specs"))),set())
            if not sources:continue
            matches.append({"article":a,"row":r.get("row"),"archiveFiles":sorted(sources),
                            "explicitArticleOrPhotoCode":a in codes,
                            "previouslyExcluded":a in excluded})
            excluded.add(a)
        result[key]=sorted(excluded)
        report[channel]=matches
    return result,report

def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);w=root/"w";d=root/"d"
        for site in (w,d):(site/"data/archive").mkdir(parents=True)
        (w/"data/archive/a.json").write_text(json.dumps({"status":"archived","articles":["123"],"detailProduct":{"variants":[{"sourceId":1,"name":"Chair","specs":"red","photoBankCode":456},{"sourceId":2,"name":"Desk","specs":"wood"}]}}))
        (d/"data/archive/b.json").write_text(json.dumps({"status":"archived","articles":["999"]}))
        rows=[{"article":"123","name":"Other","specs":"new"},{"article":"456","name":"Chair","specs":"red"},{"article":"789","name":"Desk","specs":"wood"},{"article":"999","name":"Sofa","specs":"blue"},{"article":"1000","name":"Desk","specs":"metal"}]
        p={"wholesaleExcludedArticles":[],"designerExcludedArticles":[]}
        out,r=apply_archive_guards(p,rows,w,d)
        assert out["wholesaleExcludedArticles"]==["123","456","789"]
        assert out["designerExcludedArticles"]==["999"]
        assert len(r["wholesale"])==3 and len(r["designer"])==1
        assert p=={"wholesaleExcludedArticles":[],"designerExcludedArticles":[]}
        assert apply_archive_guards(out,rows,w,d)[0]==out
    print("PASS: archive article, photo code, exact identity, independent channels and repeat safety")

if __name__=="__main__":self_test()
