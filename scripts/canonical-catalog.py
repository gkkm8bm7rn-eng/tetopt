#!/usr/bin/env python3
"""Lossless canonical catalog bundle and compiler, initially read-only to production.

One full record per variant; index projection records field presence and actual
overrides, never guesses data or recalculates grouping. Legacy catalog.json is
historical and excluded from canonical inputs; it is not deleted or changed.
"""
import argparse
import json
from pathlib import Path
from catalog_policy import ROOT, load, validate

INDEX = "data/catalog-index.json"
CATEGORIES = "data/category-assignments.json"
POLICY = "data/catalog-policy.json"
MERCHANDISING = "merchandising.json"

def without(doc, key):
    return {k:v for k,v in doc.items() if k != key}

def keyed(variants):
    by_id = {str(v["sourceId"]):v for v in variants}
    if len(by_id) != len(variants):
        raise ValueError("Duplicate variant ID")
    return by_id

def order_map(items, key):
    result = {key(v):v for v in items}
    if len(result) != len(items):
        raise ValueError("Duplicate model ID")
    return result

def source_documents():
    paths = [INDEX, CATEGORIES, POLICY, MERCHANDISING] + [
        p.relative_to(ROOT).as_posix() for p in sorted((ROOT/"data/details").glob("*.json"))]
    return {p:load(ROOT/p) for p in paths}

def pack(docs):
    index = docs[INDEX]
    shards = {p.removeprefix("data/"):d for p,d in docs.items() if p.startswith("data/details/")}
    shard_meta = {p:{"metadata":without(d,"products"),"modelOrder":list(d["products"])}
                  for p,d in shards.items()}
    models, seen = [], set()
    for short in index["products"]:
        mid, shard = short["id"], short["detailShard"]
        full = shards[shard]["products"][mid]
        if mid in seen or full["id"] != mid:
            raise ValueError("Duplicate or mismatched model "+mid)
        seen.add(mid)
        a,b = keyed(short["variants"]),keyed(full["variants"])
        if a.keys()!=b.keys():
            raise ValueError("Index and detail variant mismatch "+mid)
        variants = []
        for sid, v in b.items():
            iv = a[sid]
            variants.append({"full":v,"indexFields":list(iv),
                             "indexOverrides":{k:x for k,x in iv.items() if k not in v or v[k]!=x}})
        models.append({"indexMeta":without(short,"variants"),
                       "detailMeta":without(full,"variants"),
                       "indexVariantOrder":list(a),"variants":variants})
    if sum(len(d["products"]) for d in shards.values()) != len(models):
        raise ValueError("Unrepresented detail model")
    return {"schemaVersion":1,"kind":"tetopt-canonical-catalog",
            "indexMeta":without(index,"products"),"shards":shard_meta,"models":models,
            "categories":docs[CATEGORIES],"policy":docs[POLICY],
            "merchandising":docs[MERCHANDISING]}

def compile_bundle(bundle):
    if bundle["schemaVersion"]!=1 or bundle["kind"]!="tetopt-canonical-catalog":
        raise ValueError("Unsupported canonical bundle")
    index = {**bundle["indexMeta"],"products":[]}
    by_shard = {p:{} for p in bundle["shards"]}
    seen = set()
    for m in bundle["models"]:
        im, dm = m["indexMeta"], m["detailMeta"]
        mid, shard = im["id"], im["detailShard"]
        if mid in seen or dm["id"]!=mid:
            raise ValueError("Duplicate or mismatched model "+mid)
        seen.add(mid)
        variants = m["variants"]
        fulls = [v["full"] for v in variants]
        keyed(fulls)
        projected = {}
        for record in variants:
            full = record["full"]
            fields, overrides = record["indexFields"], record["indexOverrides"]
            if len(fields)!=len(set(fields)) or not set(overrides)<=set(fields):
                raise ValueError("Invalid index projection")
            projected[str(full["sourceId"])] = {k:overrides[k] if k in overrides else full[k] for k in fields}
        order = m["indexVariantOrder"]
        if len(order)!=len(projected) or set(order)!=set(projected):
            raise ValueError("Invalid variant order "+mid)
        index["products"].append({**im,"variants":[projected[sid] for sid in order]})
        by_shard[shard][mid] = {**dm,"variants":fulls}
    docs = {INDEX:index,CATEGORIES:bundle["categories"],POLICY:bundle["policy"],
            MERCHANDISING:bundle["merchandising"]}
    for p,s in bundle["shards"].items():
        if len(s["modelOrder"])!=len(by_shard[p]) or set(s["modelOrder"])!=set(by_shard[p]):
            raise ValueError("Invalid shard model membership "+p)
        docs["data/"+p] = {**s["metadata"],"products":{mid:by_shard[p][mid] for mid in s["modelOrder"]}}
    return docs

def serialized(value):
    return json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n"

def assert_roundtrip(docs,bundle):
    compiled = compile_bundle(json.loads(serialized(bundle)))
    if compiled.keys()!=docs.keys():
        raise ValueError("Compiled file set changed")
    for path in docs:
        if compiled[path]!=docs[path]:
            raise ValueError("Roundtrip changed data: "+path)
    if pack(compiled)!=bundle:
        raise ValueError("Canonical compilation is not idempotent")
    # JSON object key order is immaterial; model, variant and gallery arrays
    # are compared exactly, including all commercial data and unknown fields.
    return {"documents":len(docs),"models":len(bundle["models"]),
            "variants":sum(len(m["variants"]) for m in bundle["models"]),
            "galleryReferences":sum(len(v["full"].get("images",[]))
                for m in bundle["models"] for v in m["variants"]),
            "indexOverrides":sum(len(v["indexOverrides"])
                for m in bundle["models"] for v in m["variants"])}

def outside(path):
    out = path.resolve()
    if out==ROOT or ROOT in out.parents or out.exists():
        raise ValueError("Choose a new destination outside the checkout")
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="Verify all production documents without writing")
    parser.add_argument("--pack",type=Path,help="Create internal canonical snapshot outside repository")
    parser.add_argument("--compile",type=Path,help="Compile bundle to a new external directory")
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    if sum(bool(x) for x in (args.verify,args.pack,args.compile))!=1:
        parser.error("Choose one operation")
    if args.compile:
        if not args.output:
            parser.error("--compile requires --output")
        out = outside(args.output)
        bundle = load(args.compile)
        docs = compile_bundle(bundle)
        # Reject malformed shard paths before any writes.
        import re
        if any(p not in {INDEX,CATEGORIES,POLICY,MERCHANDISING} and
               not re.fullmatch(r"data/details/[0-9]+\.json",p) for p in docs):
            raise ValueError("Invalid compiled path")
        out.mkdir(parents=True)
        for path,doc in docs.items():
            dest=out/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_text(serialized(doc),encoding="utf-8")
        print("Compiled "+str(len(docs))+" documents outside checkout")
        return
    validate()
    docs = source_documents()
    bundle = pack(docs)
    stats = assert_roundtrip(docs,bundle)
    if args.pack:
        out = outside(args.pack)
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("x",encoding="utf-8") as f:
            f.write(serialized(bundle))
    print(json.dumps(stats,ensure_ascii=False))

if __name__=="__main__":
    main()
