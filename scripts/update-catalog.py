#!/usr/bin/env python3
"""Import explicit supplier patches in an isolated checkout. Input format in README."""
import argparse
import json
import runpy
from catalog_policy import ROOT, POLICY, load, install, writer_lock

COMMERCIAL = {'wholesalePrice', 'retailPrice', 'availability', 'isNew'}
MATCH = {'sourceId','modelId','name','article','supplierName','photoBankCode','axes','label','specs'}
ATTRIBUTES = {'packageWeightKg', 'packageVolumeM3', 'unitsPerPackage'}
PENDING = ROOT/'audits/catalog-intake.json'


def run(rows, apply):
    rules = load(POLICY)
    index_path = ROOT/'data/catalog-index.json'
    legacy_path = ROOT/'catalog.json'
    index, legacy = load(index_path), load(legacy_path)
    shards = {p:load(p) for p in sorted((ROOT/'data/details').glob('*.json'))}
    models = {str(v['sourceId']):(m,v) for m in index['products'] for v in m['variants']}
    full = {str(v['sourceId']):(p,v) for p,d in shards.items() for m in d['products'].values() for v in m['variants']}
    old = {str(v['sourceId']):v for m in legacy['products'] for v in m['variants']}
    queue = load(PENDING) if PENDING.exists() else {}
    docs, summary, seen = {}, {'updated':[], 'review':[], 'excluded':[]}, set()
    for patch in rows:
        sid = str(patch['sourceId'])
        if not sid.isdecimal() or sid in seen:
            raise ValueError('Invalid or repeated sourceId ' + sid)
        seen.add(sid)
        if (int(sid) in rules['removedSourceIds'] or sid in rules['aliases']
            or patch.get('modelId') in rules['removedModels']
            or any(str(patch.get(k)) in rules['excludedArticles'] for k in ('article','photoBankCode'))):
            summary['excluded'].append(sid)
            continue
        model, short = models.get(sid,(None,None))
        unsupported = set(patch) - MATCH - COMMERCIAL - {'attributes'}
        if unsupported:
            raise ValueError('Unsupported fields (media requires visual review): ' + ', '.join(sorted(unsupported)))
        attrs = patch.get('attributes',{})
        if not isinstance(attrs,dict) or set(attrs)-ATTRIBUTES:
            raise ValueError('Unrecognized logistical attribute: ' + sid)
        for k in ('retailPrice','wholesalePrice'):
            if k in patch and (type(patch[k]) is not int or patch[k]<0):
                raise ValueError('Expected integer price in rubles: ' + sid)
        if 'isNew' in patch and type(patch['isNew']) is not bool:
            raise ValueError('Invalid isNew ' + sid)
        if 'availability' in patch and not isinstance(patch['availability'],str):
            raise ValueError('Invalid availability ' + sid)
        if any(type(n) not in (int,float) or not 0 < n < float('inf') for n in attrs.values()):
            raise ValueError('Invalid logistical measurement: ' + sid)
        if model:
            path, detail = full[sid]
            identity = {**detail, 'label':short.get('label'), 'modelId':model['id']}
            changes = [k for k in MATCH-{'sourceId'} if k in patch and patch[k]!=identity.get(k)]
        else:
            changes = ['new product']
        if changes:
            if not any(patch.get(k) for k in ('article','photoBankCode')) and model is None:
                raise ValueError('New item requires supplier article: ' + sid)
            proposal = dict(patch)
            if model:
                proposal.setdefault('modelId',model['id'])
            prior = queue.get(sid,{}).get('proposal',{})
            if prior and any(prior[k]!=proposal[k] for k in set(prior)&set(proposal)&MATCH):
                raise ValueError('Conflicting pending identity. Resolve the existing proposal: '+sid)
            queue[sid] = {'reason':sorted(set(changes)|set(queue.get(sid,{}).get('reason',[]))),
                          'proposal':{**prior,**proposal}}
            docs[PENDING] = queue
            summary['review'].append(sid)
            continue
        if sid in queue:
            summary['review'].append(sid)
            continue
        updates = {k:patch[k] for k in COMMERCIAL if k in patch}
        if attrs:
            updates['attributes'] = {**detail.get('attributes',{}), **attrs}
        if any(detail.get(k)!=v for k,v in updates.items()):
            for dest in [detail,short,*([old[sid]] if sid in old else [])]:
                dest.update(updates)
            docs.update({path:shards[path], index_path:index})
            if sid in old:
                docs[legacy_path] = legacy
            summary['updated'].append(sid)
    if apply and docs:
        guard = runpy.run_path(str(ROOT/"scripts/check-catalog-transition.py"))
        paths = [p.relative_to(ROOT).as_posix() for p in shards]
        def original(path):
            return load(ROOT/path)
        def candidate(path):
            p = ROOT/path
            return docs[p] if p in docs else original(path)
        # Import runs mutate in-memory documents, not original files. No
        # supplier update can alter protected structure, even outside CI.
        before = guard["snapshot"](original, paths)[0]
        after = guard["snapshot"](candidate, paths)[0]
        if guard["differences"](before, after):
            raise ValueError("Commercial import attempted a protected structural change")
        install(docs)
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('patches')
    parser.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    with writer_lock():
        with open(args.patches,encoding='utf8') as f:
            run(json.load(f),args.apply)
