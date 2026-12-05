"""Conservative name-only model-grouping suggestions for monthly intake.

Never changes SKU identity, prices, approved photographs, existing models, or
catalog membership. Color terms are removed only as complete words/phrases;
material, mechanism, dimensions, product type and construction remain in title.
Supplier titles may omit a construction distinction already present in the
catalog, so every suggestion requires the existing structural approval gate.
"""
import re
import unicodedata
from collections import defaultdict

# Deliberately do not remove material words (бук, дуб, ткань, металл, кожа,
# натуральный) or English brand words (Black Label).
COLORS = (
    r"морская\s+волна|слоновая\s+кость|пыльная\s+роза|"
    r"серо[- ]бежев(?:ый|ая|ое|ые)|"
    r"бежев(?:ый|ая|ое|ые|ого)|оранжев(?:ый|ая|ое|ые)|"
    r"сер(?:ый|ая|ое|ые)|бел(?:ый|ая|ое|ые)|черн(?:ый|ая|ое|ые)|"
    r"зелен(?:ый|ая|ое|ые)|син(?:ий|яя|ее|ие)|голуб(?:ой|ая|ое|ые)|"
    r"розов(?:ый|ая|ое|ые)|коричнев(?:ый|ая|ое|ые)|желт(?:ый|ая|ое|ые)|"
    r"красн(?:ый|ая|ое|ые)|бордов(?:ый|ая|ое|ые)|фиолетов(?:ый|ая|ое|ые)|"
    r"бирюзов(?:ый|ая|ое|ые)|кремов(?:ый|ая|ое|ые)|графит(?:овый|овая|овое)?|"
    r"песочн(?:ый|ая|ое|ые)|горчичн(?:ый|ая|ое|ые)|оливков(?:ый|ая|ое|ые)|"
    r"мятн(?:ый|ая|ое|ые)|молочн(?:ый|ая|ое|ые)|венге|айвори|тауп|"
    r"терракот(?:овый|овая|овое)?|шоколад(?:ный|ная|ное)?|капучино|"
    r"серебрист(?:ый|ая|ое|ые)|золотист(?:ый|ая|ое|ые)"
)
COLOR_RE = re.compile(r"(?<![\w-])(?:(?:светло|темно|ярко|бледно)[ -])?(?:" + COLORS + r")(?![\w-])")

def grouping_key(name):
    title = unicodedata.normalize("NFKC", str(name or "")).casefold().replace("ё", "е")
    title = COLOR_RE.sub(" ", title)
    title = re.sub(r"[()\[\],;]+", " ", title)
    return re.sub(r"\s+", " ", title).strip(" -–—")

def name_index(records, rules):
    result = defaultdict(dict)
    for v in records:
        mid = v.get("modelId")
        if not mid:
            continue
        model_name = v.get("modelName") or v.get("name") or ""
        hidden = bool(v.get("mediaReviewHold") or str(v.get("sourceId")) in rules.get("aliases", {})
                      or str(v.get("article")) in rules.get("excludedArticles", [])
                      or mid in rules.get("removedModels", []))
        for name, kind in ((model_name, "catalog-title"), (v.get("supplierName"), "supplier-title"), (v.get("name"), "variant-title")):
            key = grouping_key(name)
            if not key:
                continue
            entry = result[key].setdefault(mid, {"modelId": mid, "modelName": model_name,
                "matchedTitles": set(), "matchKinds": set(), "sourceIds": set(), "articles": set(), "visibleMatch": False})
            entry["matchedTitles"].add(name)
            entry["matchKinds"].add(kind)
            entry["sourceIds"].add(str(v["sourceId"]))
            if v.get("article"):
                entry["articles"].add(str(v["article"]))
            entry["visibleMatch"] |= not hidden
    def clean(e):
        return {**e, **{k: sorted(e[k]) for k in ("matchedTitles", "matchKinds", "sourceIds", "articles")}}
    return {k: [clean(v) for _,v in sorted(ms.items())] for k,ms in result.items()}

# Reviewed distinct constructions are not merged merely because supplier
# names coincide. Exact membership prevents a later new model from inheriting
# an old decision without another review.
REVIEWED_SEPARATE = {
    frozenset(("model-113", "model-114a", "model-568")),
    frozenset(("model-149", "model-150")),
    frozenset(("model-152", "model-153")),
    frozenset(("model-216", "model-112")),
}

# The user's construction decisions are tied to the exact reviewed membership.
OWNER_SEPARATE_MEMBERSHIP = {
    "кресло флаффи/fluffy": {
        "model-113": {288, 290, 291, 292, 293, 1781, 1782, 1783},
        "model-113a": {20009},
        "model-114a": {294, 295, 296, 1787},
        "model-114b": {1005, 1006, 1007, 1008, 1009, 1010},
        "model-568": {1872, 1873, 1874, 1875, 1876, 1877},
    },
    "стул обеденный амура/amura": {
        "model-141": {490, 491, 492, 493, 494, 495},
        "model-142": {496, 497, 498, 499, 500, 501},
    },
}

def audit_groupings(index):
    result = []
    for key, candidates in sorted(index.items()):
        if len(candidates) < 2:
            continue
        mids = frozenset(c["modelId"] for c in candidates)
        status = "review-required"
        membership = {c["modelId"]: set(map(int, c["sourceIds"])) for c in candidates}
        if key in OWNER_SEPARATE_MEMBERSHIP:
            if membership == OWNER_SEPARATE_MEMBERSHIP[key]:
                status = "keep-separate-owner-reviewed"
        elif mids in REVIEWED_SEPARATE:
            status = "keep-separate-constructions"
        elif {c["modelId"]: (c["sourceIds"], c["articles"]) for c in candidates} == {
                "model-500": (["1682"], ["12919"]),
                "model-501": (["1683"], ["19218"])}:
            # Owner confirmed 2026-12-05: both sizes exist in stock, from
            # different supplier shipments. Not a duplicate or a data error.
            status = "keep-separate-confirmed-dimensions"
        record = {"groupingKey": key, "status": status, "models": candidates}
        if status == "keep-separate-confirmed-dimensions":
            record["ownerDecision"] = {
                "date": "2026-12-05",
                "reason": "Different shipment dimensions; both products exist. Keep separate; no further duplicate review.",
                "dimensionsCm": {"12919": [110, 41, 211], "19218": [120, 45, 210]}}
        result.append(record)
    return result

def annotate_candidates(candidates, records, rules):
    index = name_index(records, rules)
    incoming = defaultdict(list)
    for item in candidates:
        key = grouping_key(item.get("name"))
        if key:
            incoming[key].append(str(item["article"]))
    for item in candidates:
        key = grouping_key(item.get("name"))
        matches = index.get(key, [])
        # An absent exact match may indicate a new model, never a proven new SKU.
        visible = [m for m in matches if m["visibleMatch"]]
        if len(matches) == 1 and len(visible) == 1 and "catalog-title" in visible[0]["matchKinds"]:
            status = "existing-model-candidate"
        elif matches:
            status = "manual-model-choice"
        elif key and len(incoming[key]) > 1:
            status = "new-model-group-candidate"
        else:
            status = "new-model-candidate" if key else "missing-title-review"
        item.update(groupingKey=key, groupingStatus=status,
            modelGroupingCandidates=matches, proposedGroupArticles=sorted(set(incoming.get(key, []))))
    return audit_groupings(index)

# Characteristics are a conservative veto, not an alternative fuzzy name match.
# Missing specifications never count as a contradiction; no suggestion approves a SKU.
_DIMENSIONS = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?(?:\s*[-+]\s*\d+(?:[.,]\d+)?)?(?:\s*[xх×]\s*\d+(?:[.,]\d+)?(?:\s*[-+]\s*\d+(?:[.,]\d+)?)?){1,2})(?![\d.,])")
_MATERIAL = {
    "suede": r"замш",
    "leather": r"кож\s*/\s*зам|кожзам|экокож|кож[аиуе]\b",
    "textile": r"ткан|вельвет|велюр|букле|флок|бархат|рогожк",
}
def construction_evidence(specs):
    text = unicodedata.normalize("NFKC", str(specs or "")).casefold().replace("ё", "е")
    result = {}
    materials = {kind for kind, pattern in _MATERIAL.items() if re.search(pattern, text)}
    if materials:
        result["upholsteryFamily"] = tuple(sorted(materials))
    dimensions = _DIMENSIONS.findall(text)
    if len(dimensions) == 1:
        parts = re.split(r"[xх×]", dimensions[0])
        # Do not confuse a single two-part cross section with complete dimensions.
        if len(parts) == 3:
            from decimal import Decimal
            result["dimensions"] = tuple(
                re.sub(r"\d+(?:[.,]\d+)?", lambda m: format(Decimal(m[0].replace(",", ".")).normalize(), "f"),
                       re.sub(r"\s+", "", part)) for part in parts)
    if re.search(r"опора\s*360|поворотн", text) and not re.search(r"неповоротн|не\s+поворотн", text):
        result["base"] = ("swivel",)
    elif re.search(r"опора\s*д40|неповоротн|не\s+поворотн", text):
        result["base"] = ("static",)
    return result

def conflicting_evidence(a, b):
    return sorted(k for k in a.keys() & b.keys() if a[k] != b[k])

def guard_candidate_construction(candidates, records, rules):
    """Flag conflicting materials/dimensions/base even if names match.
    Mixed or incomplete evidence is a review hold, never a forced reassignment.
    Existing user-approved groups remain unchanged.
    """
    incoming = defaultdict(list)
    existing = defaultdict(list)
    for v in records:
        if not v.get("mediaReviewHold") and str(v["sourceId"]) not in rules.get("aliases", {}):
            existing[v.get("modelId")].append(construction_evidence(v.get("specs")))
    for item in candidates:
        evidence = construction_evidence(item.get("specs"))
        item["constructionEvidence"] = evidence
        if item["groupingStatus"] == "new-model-group-candidate":
            incoming[item["groupingKey"]].append(item)
        elif item["groupingStatus"] == "existing-model-candidate" and len(item["modelGroupingCandidates"]) == 1:
            mid = item["modelGroupingCandidates"][0]["modelId"]
            comparisons = [conflicting_evidence(evidence, e) for e in existing[mid]]
            if comparisons and all(comparisons):
                item["groupingStatus"] = "manual-construction-choice"
                item["constructionReview"] = {"reason": "No compatible explicit construction evidence in proposed existing model",
                    "modelId": mid, "conflictingFields": sorted({k for c in comparisons for k in c})}
    for items in incoming.values():
        conflicts = {k for a in items for b in items
            for k in conflicting_evidence(a["constructionEvidence"], b["constructionEvidence"])}
        if not conflicts:
            continue
        if any(not conflicts <= item["constructionEvidence"].keys() for item in items):
            for item in items:
                item["groupingStatus"] = "manual-construction-choice"
                item["constructionReview"] = {"reason": "Mixed and incomplete construction evidence", "conflictingFields": sorted(conflicts)}
            continue
        subgroups = defaultdict(list)
        for item in items:
            key = tuple((k, item["constructionEvidence"][k]) for k in sorted(conflicts))
            subgroups[key].append(item)
        for subgroup in subgroups.values():
            articles = sorted(str(item["article"]) for item in subgroup)
            for item in subgroup:
                item["proposedGroupArticles"] = articles
                item["groupingStatus"] = "new-model-group-candidate" if len(articles) > 1 else "new-model-candidate"
                item["constructionReview"] = {"reason": "Split provisional title group by explicit characteristics; verify product and photos before approval",
                    "conflictingFields": sorted(conflicts)}

def self_test():
    soft = "Стул Макси/Maxi (мягкое сиденье)"
    names = [soft, "Стул Макси/Maxi (мягкое сиденье Бежевый)",
             "Стул Макси/Maxi (мягкое сиденье Морская волна)",
             "Стул Макси/Maxi (мягкое сиденье Оранжевый)"]
    assert len({grouping_key(n) for n in names}) == 1
    for other in ("Стул Макси/Maxi (жесткое сиденье)", soft+" поворотная опора",
                  soft+" металл", soft+" натуральный бук", soft+" 48см"):
        assert grouping_key(other) != grouping_key(soft)
    assert grouping_key("Шкаф Black Label") != grouping_key("Шкаф Label")
    assert grouping_key("Стул АБ-оранжевый") != grouping_key("Стул АБ")
    records = [{"sourceId":273,"modelId":"model-105","modelName":soft,"name":names[1],
                "supplierName":names[1],"article":"13134"},
               {"sourceId":264,"modelId":"model-100","modelName":"Стул жесткое сиденье Макси/Maxi",
                "name":"Стул жесткое сиденье Макси/Maxi","article":"10463"}]
    new = [{"article":"99901","name":names[2],"specs":"different text, not a grouping input"},
           {"article":"99902","name":"Стул Новый (бежевый)"},
           {"article":"99903","name":"Стул Новый (оранжевый)"},
           {"article":"99904","name":"Стул Новый с поворотной опорой"}]
    assert not annotate_candidates(new, records, {})
    assert new[0]["groupingStatus"] == "existing-model-candidate"
    assert [m["modelId"] for m in new[0]["modelGroupingCandidates"]] == ["model-105"]
    assert new[1]["proposedGroupArticles"] == ["99902","99903"]
    assert new[2]["groupingStatus"] == "new-model-group-candidate"
    assert new[3]["groupingStatus"] == "new-model-candidate"
    records += [{"sourceId":275,"modelId":"other","modelName":"Стул Макси/Maxi поворотный",
                 "supplierName":names[2],"article":"10473"}]
    assert annotate_candidates(new, records, {}) and new[0]["groupingStatus"] == "manual-model-choice"
    # Owner-confirmed Black Label distinction is exact, not a blanket title exemption.
    title = "Шкаф книжный Black Label (мод. DA-2289)"
    black = [{"sourceId":1682,"modelId":"model-500","modelName":title,"article":"12919"},
             {"sourceId":1683,"modelId":"model-501","modelName":title,"article":"19218"}]
    audit = audit_groupings(name_index(black, {}))
    assert len(audit) == 1 and audit[0]["status"] == "keep-separate-confirmed-dimensions"
    assert audit[0]["ownerDecision"]["dimensionsCm"]["12919"] == [110,41,211]
    changed = [dict(black[0]), dict(black[1],article="99999")]
    assert audit_groupings(name_index(changed, {}))[0]["status"] == "review-required"
    assert audit_groupings(name_index(black + [
        dict(black[0],sourceId=9999,article="99998")], {}))[0]["status"] == "review-required"
    slim = [{"article": "1", "name": "Кресло Слим/Slim", "specs": "иск. кожа, коричневый"},
            {"article": "2", "name": "Кресло Слим/Slim", "specs": "иск. кожа, серый"},
            {"article": "3", "name": "Кресло Слим/Slim", "specs": "иск. замша, серый"}]
    annotate_candidates(slim, [], {})
    guard_candidate_construction(slim, [], {})
    assert slim[0]["proposedGroupArticles"] == ["1", "2"]
    assert slim[2]["proposedGroupArticles"] == ["3"] and slim[2]["groupingStatus"] == "new-model-candidate"
    assert construction_evidence("металл, 49.5 х 41 х 93,5 см") == construction_evidence("металл, 49,5х41х93.5см")
    assert conflicting_evidence(construction_evidence("опора 360 Д40"), construction_evidence("опора Д40")) == ["base"]
    assert not conflicting_evidence(construction_evidence("опора 360"), construction_evidence("опора 360 Д40"))
    print("PASS: construction review veto, normalized dimensions, material subgroup suggestions")
    print("PASS: title-only grouping, color vocabulary, construction/material retention, existing/new/ambiguous groups, owner-confirmed Black Label separation")

if __name__ == "__main__":
    self_test()
