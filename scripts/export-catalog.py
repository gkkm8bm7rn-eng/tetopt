#!/usr/bin/env python3
"""Build a single up-to-date catalog JSON from the validated storefront sources.
The generated snapshot is an export, not another editable source of truth.
"""
# Maintenance v2: never run a pre-versioned writer against a release checkout.
from pathlib import Path as _ReleaseGuardPath
_release_guard_root = _ReleaseGuardPath(__file__).resolve().parents[1]
_release_guard_app = _release_guard_root / 'app.js'
if (_release_guard_root / 'data/current-public-release.json').exists() or (_release_guard_app.exists() and 'data/releases/' in _release_guard_app.read_text(encoding='utf-8')):
    raise SystemExit('RELEASE BLOCKED: legacy catalog entry point. Use scripts/release-maintenance-v2.cjs; preserve the active snapshot.')

import argparse
import json
import subprocess
from pathlib import Path
from catalog_policy import ROOT, POLICY, load, validate

def export_catalog(include_internal=False):
    index = load(ROOT/'data/catalog-index.json')
    categories = load(ROOT/'data/category-assignments.json')
    rules = load(POLICY)
    shards = {p.relative_to(ROOT/'data').as_posix():load(p)
              for p in sorted((ROOT/'data/details').glob('*.json'))}
    result = []
    seen = set()
    for model in index['products']:
        detail = shards[model['detailShard']]['products'][model['id']]
        by_id = {str(v['sourceId']):v for v in detail['variants']}
        variants = []
        for short in model['variants']:
            sid = str(short['sourceId'])
            full = by_id[sid]
            held = bool(short.get('mediaReviewHold'))
            alias = sid in rules['aliases']
            if (held or alias) and not include_internal:
                continue
            if sid in seen:
                raise ValueError('Duplicate source ID '+sid)
            seen.add(sid)
            # Do not export supplier wholesale cost, source workbooks, archived products,
            # or internal photo-review records to the designer-facing snapshot.
            keys = ('sourceId','article','supplierName','name','specs','axes',
                    'wholesalePrice','retailPrice','availability','isNew','attributes',
                    'primaryImage','images','mediaRevision')
            v = {k:full[k] for k in keys if k in full}
            v['article'] = str(full['article']) if full.get('article') else None
            v['label'] = short.get('label')
            v['categoryCodes'] = categories['assignments'].get(sid, [])
            if include_internal:
                v['status'] = 'alias' if alias else 'media-hold' if held else 'visible'
                if alias:
                    v['canonicalSourceId'] = rules['aliases'][sid]
            variants.append(v)
        if variants:
            result.append({k:model[k] for k in ('id','name','category','collection') if k in model} |
                          {'variants':variants,'variantCount':len(variants)})
    flat = [v for m in result for v in m['variants']]
    return {'schemaVersion':1,'kind':'tetopt-catalog-export',
            'scope':'internal' if include_internal else 'visible-storefront',
            'categoryLabels':categories['categoryLabels'],
            'stats':{'models':len(result),'variants':len(flat),
                     'withArticle':sum(bool(v['article']) for v in flat),
                     'withoutArticle':sum(not v['article'] for v in flat)},
            'products':result}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--internal',action='store_true',help='Include hidden aliases and review holds for internal use only')
    parser.add_argument('--require-articles',action='store_true',help='Reject incomplete article coverage')
    args = parser.parse_args()
    validate()
    doc = export_catalog(args.internal)
    if args.require_articles and doc['stats']['withoutArticle']:
        raise SystemExit('Article coverage incomplete: '+str(doc['stats']['withoutArticle']))
    out = args.output.resolve()
    # Do not overwrite any live catalog file or commit a second source of truth.
    if out == ROOT or ROOT in out.parents:
        raise SystemExit('Choose an export destination outside the repository')
    if out.exists():
        raise SystemExit('Destination already exists; choose a new snapshot filename')
    out.parent.mkdir(parents=True,exist_ok=True)
    doc['sourceCommit'] = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    doc['workingTreeDirty'] = bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip())
    out.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(doc['stats'],ensure_ascii=False))

if __name__ == '__main__':
    main()
