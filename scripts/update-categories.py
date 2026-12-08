"""Transactional implementation of the apply-categories.mjs entry point."""
# Maintenance v2: never run a pre-versioned writer against a release checkout.
from pathlib import Path as _ReleaseGuardPath
_release_guard_root = _ReleaseGuardPath(__file__).resolve().parents[1]
_release_guard_app = _release_guard_root / 'app.js'
if (_release_guard_root / 'data/current-public-release.json').exists() or (_release_guard_app.exists() and 'data/releases/' in _release_guard_app.read_text(encoding='utf-8')):
    raise SystemExit('RELEASE BLOCKED: legacy catalog entry point. Use scripts/release-maintenance-v2.cjs; preserve the active snapshot.')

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
