"""Transactional implementation of the apply-categories.mjs entry point."""
from collections import Counter
import json
from catalog_policy import ROOT, load, install, writer_lock


def apply():
    assignments=load(ROOT/'data/category-assignments.json')
    paths=[ROOT/'catalog.json',ROOT/'data/catalog-index.json',*sorted((ROOT/'data/details').glob('*.json'))]
    changes={}
    counts=Counter()
    for path in paths:
        doc=load(path)
        products=doc['products']
        for m in products.values() if isinstance(products,dict) else products:
            codes=sorted({code for v in m['variants'] for code in assignments['assignments'].get(str(v['sourceId']),[])},key=int)
            if codes:
                label=assignments['categoryLabels'][codes[0]]
                if codes!=m.get('categoryCodes') or label!=m.get('category'):
                    m.update(categoryCodes=codes,category=label)
                    changes[path]=doc
            if path.name=='catalog-index.json':
                counts.update(codes)
    install(changes)
    print(json.dumps({'productCounts':counts,'updatedFiles':len(changes)}))


if __name__=='__main__':
    with writer_lock():
        apply()
