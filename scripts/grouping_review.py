"""Apply reviewed title-first grouping decisions, never approve SKU creation.
Exact row and model identity fingerprints prevent reuse after source changes.
Commercial fields and gallery files are never modified here.
"""
import hashlib
import json
from catalog_policy import ROOT, load
from name_grouping import grouping_key


def norm(value):
    return " ".join(str(value or "").casefold().replace("ё", "е").split())


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()


def signature(v):
    return [str(v["sourceId"]), v["modelId"], v.get("article"), v.get("photoBankCode"),
            norm(v.get("name")), norm(v.get("specs")), bool(v.get("mediaReviewHold"))]


def registry():
    doc = load(ROOT / "audits/reviewed-grouping-2026-12-05.json")
    if doc.get("schemaVersion") != 1:
        raise ValueError("Invalid grouping decisions schema")
    return doc["decisions"]


def reviewed_decision(article, row, records, rules, decisions):
    d = decisions.get(article)
    if not d or digest([norm(row.get("name")), norm(row.get("specs"))]) != d["rowIdentitySha256"]:
        return None
    group = [v for v in records if v.get("modelId") == d["modelId"]]
    if not group or digest(sorted(signature(v) for v in group)) != d["modelIdentitySha256"]:
        return None
    visible = {str(v["sourceId"]) for v in group if not v.get("mediaReviewHold")
               and str(v["sourceId"]) not in rules.get("aliases", {})}
    if not visible or not set(d["possibleSourceIds"]) <= visible or d["modelId"] in rules.get("removedModels", []):
        return None
    return d


def group_review(row, conflicts):
    # Model membership and article identity are distinct questions. In a future
    # unmatched row, a unique exact title establishes a grouping suggestion,
    # but does not authorize creation or reuse of a particular SKU.
    if not conflicts:
        return {}
    mids = {v.get("modelId") for v in conflicts.values()}
    key = grouping_key(row.get("name"))
    if len(mids) == 1 and None not in mids and key and all(
            grouping_key(v.get("modelName")) == key for v in conflicts.values()):
        return {"groupingStatus": "existing-model-candidate", "confirmedModelId": next(iter(mids)),
                "skuReviewStatus": "identity-review-only"}
    return {}
