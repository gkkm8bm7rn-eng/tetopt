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
                "matchedTitles": set(), "matchKinds": set(), "sourceIds": set(), "visibleMatch": False})
            entry["matchedTitles"].add(name)
            entry["matchKinds"].add(kind)
            entry["sourceIds"].add(str(v["sourceId"]))
            entry["visibleMatch"] |= not hidden
    def clean(e):
        return {**e, **{k: sorted(e[k]) for k in ("matchedTitles", "matchKinds", "sourceIds")}}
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

def audit_groupings(index):
    result = []
    for key, candidates in sorted(index.items()):
        if len(candidates) < 2:
            continue
        mids = frozenset(c["modelId"] for c in candidates)
        status = "review-required"
        if mids in REVIEWED_SEPARATE:
            status = "keep-separate-constructions"
        elif mids == frozenset(("model-500", "model-501")):
            status = "supplier-dimensions-conflict"
        result.append({"groupingKey": key, "status": status, "models": candidates})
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
    print("PASS: title-only grouping, color vocabulary, construction/material retention, existing/new/ambiguous groups")

if __name__ == "__main__":
    self_test()
