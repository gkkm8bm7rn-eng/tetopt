#!/usr/bin/env python3
"""Fail closed on unapproved changes to the complete published catalog.
Commercial updates are allowed; structural/media decisions require a separate
reviewed migration with exact before/after hashes; no generic bypass.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMERCIAL = {"wholesalePrice", "retailPrice", "availability", "isNew"}
LOGISTICS = {"unitsPerPackage", "packageWeightKg", "packageVolumeM3"}
ABSENT = object()
PLAN_DIR = 'audits/structural-transitions'

def digest(value):
    if value is ABSENT:
        return None
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def at_commit(commit, path):
    return json.loads(subprocess.check_output(
        ["git", "show", commit + ":" + path], cwd=ROOT))

def current(path):
    return json.loads((ROOT / path).read_bytes())

def snapshot(read, shard_paths):
    protected, commercial = {}, {}
    def add(key, value):
        if key in protected:
            raise ValueError("Duplicate protected key: " + key)
        protected[key] = value
    def variant(key, v):
        fixed = {k: val for k, val in v.items() if k not in COMMERCIAL}
        if isinstance(fixed.get("attributes"), dict):
            attrs = {k: val for k, val in fixed["attributes"].items() if k not in LOGISTICS}
            if attrs:
                fixed["attributes"] = attrs
            else:
                fixed.pop("attributes")
        add(key, fixed)
        commercial[key] = {k: val for k, val in v.items() if k in COMMERCIAL}
        if isinstance(v.get("attributes"), dict):
            commercial[key].update({"attributes."+k: val for k,val in
                                    v["attributes"].items() if k in LOGISTICS})
    def model(key, m):
        add(key, {k: val for k, val in m.items() if k != "variants"})
        add(key + "/variant-order", [v["sourceId"] for v in m["variants"]])
        for v in m["variants"]:
            variant(key + "/variant/" + str(v["sourceId"]), v)
    index = read("data/catalog-index.json")
    add("index/metadata", {k: v for k,v in index.items() if k != "products"})
    add("index/model-order", [m["id"] for m in index["products"]])
    for m in index["products"]:
        model("index/model/" + m["id"], m)
    add("details/shards", sorted(shard_paths))
    for path in sorted(shard_paths):
        d = read(path)
        add(path + "/metadata", {k:v for k,v in d.items() if k != "products"})
        for mid,m in d["products"].items():
            model(path + "/model/" + mid, m)
    for path in ("data/catalog-policy.json", "data/category-assignments.json", "merchandising.json"):
        add(path, read(path))
    # Legacy file is not a source of truth, but its existing records must not
    # silently regress, disappear, or be regrouped during a commercial import.
    legacy = read("catalog.json")
    add("legacy/metadata", {k:v for k,v in legacy.items() if k != "products"})
    add("legacy/model-order", [m["id"] for m in legacy["products"]])
    for m in legacy["products"]:
        model("legacy/model/" + m["id"], m)
    return protected, commercial

def differences(before, after):
    return [{"key": k, "before": digest(before.get(k, ABSENT)),
             "after": digest(after.get(k, ABSENT))}
            for k in sorted(before.keys() | after.keys())
            if digest(before.get(k, ABSENT)) != digest(after.get(k, ABSENT))]

def validate_plan(plan, base, changes):
    """Match the entire candidate, not merely the set of affected IDs."""
    if not isinstance(plan, dict) or set(plan) != {"schemaVersion", "baseCommit",
            "reason", "ownerDecisionRef", "changes"}:
        raise ValueError("Invalid structural decision schema")
    if type(plan["schemaVersion"]) is not int or plan["schemaVersion"] != 1 or plan["baseCommit"] != base:
        raise ValueError("Structural decision belongs to another base")
    for key in ("reason", "ownerDecisionRef"):
        if not isinstance(plan[key], str) or not plan[key].strip():
            raise ValueError("Missing structural decision " + key)
    if not changes or plan["changes"] != changes:
        raise ValueError("Structural decision does not exactly match candidate")

def plan_files(base):
    old = subprocess.check_output(["git","ls-tree","-r","--name-only",base,"--",PLAN_DIR],
                                  cwd=ROOT,text=True).splitlines()
    old = set(old)
    folder = ROOT / PLAN_DIR
    new = {p.relative_to(ROOT).as_posix() for p in folder.rglob("*") if p.is_file()}
    if not old <= new:
        raise ValueError("Historical structural decision removed")
    for path in old:
        original = subprocess.check_output(["git","show",base+":"+path],cwd=ROOT)
        if original != (ROOT/path).read_bytes():
            raise ValueError("Historical structural decision edited: "+path)
    return new-old

def self_test():
    from copy import deepcopy
    paths = ["data/details/001.json"]
    v = {"sourceId": 1, "article":"A", "specs":"red", "images":["a","b"],
         "wholesalePrice":10, "attributes":{"unitsPerPackage":2,"material":"wood"}}
    m = {"id":"m", "name":"M", "variants":[v, {"sourceId":2,"article":"B"}]}
    docs = {"data/catalog-index.json":{"products":[m]},
            paths[0]:{"products":{"m":m}},
            "data/catalog-policy.json":{"aliases":{}},
            "data/category-assignments.json":{"assignments":{"1":["a"]}},
            "merchandising.json":{"order":["m"]},
            "catalog.json":{"products":[m]}}
    a, _ = snapshot(docs.__getitem__, paths)
    candidate = deepcopy(docs)
    cv = candidate["data/catalog-index.json"]["products"][0]["variants"][0]
    cv.update(wholesalePrice=11, availability="yes")
    cv["attributes"]["unitsPerPackage"] = 3
    assert not differences(a, snapshot(candidate.__getitem__, paths)[0])
    cases = {
        "group-order": lambda d: d["data/catalog-index.json"]["products"][0]["variants"].reverse(),
        "model-id": lambda d: d["data/catalog-index.json"]["products"][0].update(id="other"),
        "article": lambda d: d["data/catalog-index.json"]["products"][0]["variants"][0].update(article="X"),
        "gallery": lambda d: d[paths[0]]["products"]["m"]["variants"][0]["images"].reverse(),
        "merchandising": lambda d: d["merchandising.json"]["order"].append("other"),
        "category": lambda d: d["data/category-assignments.json"]["assignments"].update({"1":["b"]}),
        "exclusion": lambda d: d["data/catalog-policy.json"]["aliases"].update({"1":2}),
        "delete": lambda d: d["data/catalog-index.json"]["products"][0]["variants"].pop(),
        "add": lambda d: d["data/catalog-index.json"]["products"][0]["variants"].append({"sourceId":3}),
        "material": lambda d: d[paths[0]]["products"]["m"]["variants"][0]["attributes"].update(material="metal"),
    }
    for name, mutate in cases.items():
        candidate = deepcopy(docs)
        mutate(candidate)
        assert differences(a, snapshot(candidate.__getitem__, paths)[0]), name
    candidate = deepcopy(docs)
    cases["group-order"](candidate)
    changes = differences(a, snapshot(candidate.__getitem__, paths)[0])
    base = "a"*40
    plan = {"schemaVersion":1,"baseCommit":base,"reason":"test reason",
            "ownerDecisionRef":"TEST ONLY", "changes":changes}
    validate_plan(plan, base, changes)
    bad = [dict(plan, baseCommit="b"*40), dict(plan, reason=""),
           dict(plan, ownerDecisionRef=""), dict(plan, changes=[]),
           dict(plan, changes=changes+[{"key":"extra","before":None,"after":"x"}]),
           dict(plan, changes=[dict(c, after="wrong") for c in changes])]
    for invalid in bad:
        try:
            validate_plan(invalid, base, changes)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid structural decision accepted")
    print("PASS: commercial changes allowed; " + str(len(cases)) +
          " protected mutations detected; exact plan accepted and " +
          str(len(bad)) + " invalid plans rejected")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--propose", action="store_true", help="Print unsigned exact decision draft; never writes or approves it")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    if not args.base:
        if args.self_test:
            return
        parser.error("base commit required")
    base = subprocess.check_output(["git","rev-parse","--verify",args.base+"^{commit}"],
                                   cwd=ROOT,text=True).strip()
    old_paths = subprocess.check_output(["git","ls-tree","-r","--name-only",base,"--","data/details"],
                                        cwd=ROOT,text=True).splitlines()
    old_paths = [p for p in old_paths if p.endswith(".json")]
    new_paths = [p.relative_to(ROOT).as_posix() for p in (ROOT/"data/details").glob("*.json")]
    old, old_commercial = snapshot(lambda p: at_commit(base,p),old_paths)
    new, new_commercial = snapshot(current,new_paths)
    changes = differences(old,new)
    commercial = differences(old_commercial,new_commercial)
    if args.propose:
        print(json.dumps({"schemaVersion":1,"baseCommit":base,"reason":"",
                          "ownerDecisionRef":"","changes":changes},ensure_ascii=False,indent=2))
        return
    added = plan_files(base)
    print(json.dumps({"base":base,"protectedRecords":len(old),
                      "protectedChanges":len(changes),"commercialRecordsChanged":len(commercial)},
                     ensure_ascii=False))
    if changes:
        expected = PLAN_DIR + "/" + base + ".json"
        if added != {expected}:
            for change in changes[:30]:
                print(json.dumps(change,ensure_ascii=False))
            raise SystemExit("Protected catalog changed: exact reviewed decision required")
        validate_plan(current(expected), base, changes)
        print("Exact structural decision matched. Owner authorization must be verified by reviewer.")
    elif added:
        raise SystemExit("Unexpected structural decision without protected changes")

if __name__ == "__main__":
    main()
