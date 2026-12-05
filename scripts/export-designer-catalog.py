#!/usr/bin/env python3
"""Separate, allowlisted designer catalog package. Never publishes or modifies a site.

Product display names, labels and specs are already public storefront content.
No price, stock, supplier identifiers, internal IDs, paths, or approval ledger
is exported. Photo pixels and color profiles are preserved; EXIF/XMP is removed.
Embedded logos/text and color profile contents still require human review if
supplier anonymity is a requirement. Public IDs are not security credentials.
"""
import argparse
import hashlib
import json
import re
import struct
import tempfile
import uuid
from pathlib import Path
from catalog_policy import ROOT, POLICY, load, validate

NS = uuid.uuid5(uuid.NAMESPACE_URL, "forma-home-designer-catalog-v1")
def public_id(kind, value):
    return str(uuid.uuid5(NS, kind+":"+str(value)))

def static_webp(data):
    """Preserve compressed visual chunks, strip EXIF/XMP and their flags."""
    if len(data)<12 or data[:4]!=b"RIFF" or data[8:12]!=b"WEBP":
        raise ValueError("Not WebP")
    if struct.unpack_from("<I",data,4)[0]+8!=len(data):
        raise ValueError("Invalid RIFF length")
    parts, visual, pos = [], [], 12
    while pos<len(data):
        if pos+8>len(data):
            raise ValueError("Truncated chunk")
        tag, size = struct.unpack_from("<4sI",data,pos)
        start, end = pos+8, pos+8+size
        pos = end+(size%2)
        if pos>len(data):
            raise ValueError("Invalid chunk size")
        body = data[start:end]
        if tag in (b"EXIF",b"XMP "):
            continue
        if tag==b"VP8X":
            if len(body)!=10 or body[0]&2:
                raise ValueError("Animated or invalid extended WebP")
            body=bytes([body[0]&~12])+body[1:]
        elif tag in (b"VP8 ",b"VP8L",b"ALPH",b"ICCP"):
            if tag in (b"VP8 ",b"VP8L"):
                visual.append(tag)
        else:
            raise ValueError("Unsupported WebP chunk "+repr(tag))
        parts.append(tag+struct.pack("<I",len(body))+body+(b"\x00" if len(body)%2 else b""))
    if len(visual)!=1:
        raise ValueError("Missing or repeated visual payload")
    payload=b"WEBP"+b"".join(parts)
    return b"RIFF"+struct.pack("<I",len(payload))+payload

def build(output=None):
    index=load(ROOT/"data/catalog-index.json")
    cat=load(ROOT/"data/category-assignments.json")
    rules=load(POLICY)
    shards={p.relative_to(ROOT/"data").as_posix():load(p)
            for p in sorted((ROOT/"data/details").glob("*.json"))}
    products, seen, by_path, emitted = [],set(),{},set()
    def photo(path):
        if path in by_path:
            return by_path[path]
        if not re.fullmatch(r"assets/products/[0-9]+/[^/]+\.webp",path):
            raise ValueError("Unexpected image path")
        src=(ROOT/path).resolve()
        if ROOT not in src.parents:
            raise ValueError("Image escaped repository")
        clean=static_webp(src.read_bytes())
        name="media/"+hashlib.sha256(clean).hexdigest()+".webp"
        if output is not None and name not in emitted:
            (output/name).write_bytes(clean)
        emitted.add(name)
        by_path[path]=name
        return name
    for m in index["products"]:
        mid=m["id"]
        full=shards[m["detailShard"]]["products"][mid]
        rows={str(v["sourceId"]):v for v in full["variants"]}
        variants=[]
        for short in m["variants"]:
            sid=str(short["sourceId"])
            if sid in rules["aliases"] or short.get("mediaReviewHold"):
                continue
            v=rows[sid]
            if sid in seen or not v.get("galleryVisuallyReviewed") or not v.get("primaryImageVerified"):
                raise ValueError("Unapproved or duplicate variant")
            seen.add(sid)
            if not v.get("images") or v["images"][0]!=v["primaryImage"]:
                raise ValueError("Invalid gallery")
            gallery=[photo(p) for p in v["images"]]
            axes={k:{field:val[field] for field in ("label","hex") if field in val}
                  for k,val in v.get("axes",{}).items() if k in ("soft","hard")}
            variants.append({"id":public_id("variant",sid),"name":v["name"],
                             "label":short.get("label"),"specs":v["specs"],
                             "axes":axes,"categories":[cat["categoryLabels"][str(k)]
                                for k in cat["assignments"].get(sid,[])],
                             "primaryImage":gallery[0],"images":gallery})
        if variants:
            products.append({"id":public_id("model",mid),"name":m["name"],
                             "variants":variants})
    flat=[v for m in products for v in m["variants"]]
    if len({v["id"] for v in flat})!=len(flat):
        raise ValueError("Public ID collision")
    if len({m["id"] for m in products})!=len(products):
        raise ValueError("Public model ID collision")
    # Explicit, nested schemas: no copy of arbitrary supplier or internal objects.
    for m in products:
        assert set(m)=={"id","name","variants"}
        for v in m["variants"]:
            assert set(v)=={"id","name","label","specs","axes","categories","primaryImage","images"}
            assert all(set(a)<={"label","hex"} for a in v["axes"].values())
            assert all(re.fullmatch(r"media/[0-9a-f]{64}\.webp",p) for p in v["images"])
    stats={"models":len(products),"variants":len(flat),"galleryReferences":sum(len(v["images"]) for v in flat),
           "uniqueMediaFiles":len(emitted)}
    return {"schemaVersion":1,"kind":"forma-home-designer-catalog","stats":stats,"products":products}

def self_test():
    def chunk(tag,body):
        return tag+struct.pack("<I",len(body))+body+(b"\x00" if len(body)%2 else b"")
    payload=b"WEBP"+chunk(b"VP8X",bytes([12])+bytes(9))+chunk(b"VP8L",b"visual")+chunk(b"EXIF",b"private")+chunk(b"XMP ",b"private")
    src=b"RIFF"+struct.pack("<I",len(payload))+payload
    clean=static_webp(src)
    assert b"private" not in clean and b"visual" in clean and clean[20]==0
    assert static_webp(clean)==clean

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--verify",action="store_true")
    group.add_argument("--output",type=Path)
    args=parser.parse_args()
    self_test()
    validate()
    if args.verify:
        doc=build()
    else:
        out=args.output.resolve()
        if out==ROOT or ROOT in out.parents or out.exists():
            raise ValueError("Choose new external directory")
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="forma-designer-",dir=out.parent) as tmp:
            package=Path(tmp)/"package"
            package.mkdir()
            (package/"media").mkdir()
            doc=build(package)
            (package/"catalog.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            if out.exists():
                raise ValueError("Destination exists")
            package.rename(out)
    print(json.dumps(doc["stats"],ensure_ascii=False))

if __name__=="__main__":
    main()
