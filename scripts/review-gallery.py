#!/usr/bin/env python3
"""Apply a witnessed visual review with expected identity, previous revision and per-file hashes."""
# Maintenance v2: never run a pre-versioned writer against a release checkout.
from pathlib import Path as _ReleaseGuardPath
_release_guard_root = _ReleaseGuardPath(__file__).resolve().parents[1]
_release_guard_app = _release_guard_root / 'app.js'
if (_release_guard_root / 'data/current-public-release.json').exists() or (_release_guard_app.exists() and 'data/releases/' in _release_guard_app.read_text(encoding='utf-8')):
    raise SystemExit('RELEASE BLOCKED: legacy catalog entry point. Use scripts/release-maintenance-v2.cjs; preserve the active snapshot.')

import argparse
import re
from catalog_policy import (ROOT,AUDIT,POLICY,load,blob,identity,lock_gallery,shard_revision,
                            recount,sync_legacy_media,install,writer_lock)


def prepare_intake(req, index, ledger):
    """Prepare a pending identity in memory. Move/merge operations remain separate owner decisions."""
    sid = str(req['sourceId'])
    queue_path = ROOT/'audits/catalog-intake.json'
    queue = load(queue_path)
    pending = queue[sid]['proposal']
    model_id = pending['modelId']
    model = next((p for p in index['products'] if p['id']==model_id),None)
    current = next(((p,v) for p in index['products'] for v in p['variants'] if str(v['sourceId'])==sid),None)
    if current and current[0]['id']!=model_id:
        raise ValueError('Group change requires a separately approved catalog migration')
    if model is None:
        descriptor = req['newModel']
        if not re.fullmatch(r'model-[\w-]+',model_id):
            raise ValueError('Invalid model id')
        model = {k:descriptor[k] for k in ('name','category','collection','detailShard')}
        model.update(id=model_id,variants=[],variantCount=0)
        if not re.fullmatch(r'details/\d+\.json',model['detailShard']):
            raise ValueError('Invalid shard')
        index['products'].append(model)
    path=ROOT/'data'/model['detailShard']
    shard=load(path) if path.exists() else {'schemaVersion':2,'products':{}}
    full=shard['products'].setdefault(model_id,{k:v for k,v in model.items() if k not in ('variants','detailShard','detailMediaRevision')})
    full.setdefault('variants',[])
    if current:
        short=current[1]
        detail=next(v for v in full['variants'] if str(v['sourceId'])==sid)
        row=next(r for r in ledger['rows'] if r['sourceId']==sid)
    else:
        if not all(pending.get(k) is not None for k in ('article','specs','label','wholesalePrice','retailPrice','name')):
            raise ValueError('A new item needs article, name, label, specifications and both prices')
        short={'sourceId':int(sid),'mediaRevision':None}
        detail={'sourceId':int(sid),'category':model['category'],'collection':model['collection']}
        row={'sourceId':sid,'galleryPaths':[],'galleryBlobs':[],'shard':model['detailShard']}
        ledger['rows'].append(row)
        model['variants'].append(short)
        full['variants'].append(detail)
    for k,v in pending.items():
        if k not in ('sourceId','modelId','label'):
            detail[k]=v
        if k not in ('sourceId','modelId','photoBankCode','name'):
            short[k]=v
    row.update(productId=model_id,name=model['name'],specs=detail['specs'],article=detail.get('article'))
    row['identitySha256']=identity(model,detail,short.get('label'))
    full['variantCount']=model['variantCount']=len(model['variants'])
    categories_path=ROOT/'data/category-assignments.json'
    categories=load(categories_path)
    codes=req.get('categoryCodes',categories['assignments'].get(sid))
    if not codes or any(k not in categories['categoryLabels'] for k in codes):
        raise ValueError('Supply categoryCodes from the catalog')
    categories['assignments'][sid]=codes
    del queue[sid]
    return model,short,path,shard,detail,row,{categories_path:categories,queue_path:queue}


def review(req, preview=False):
    sid=str(req['sourceId'])
    index_path=ROOT/'data/catalog-index.json'
    legacy_path=ROOT/'catalog.json'
    index,ledger,legacy=load(index_path),load(AUDIT),load(legacy_path)
    docs={}
    if req.get('approveIntake'):
        m,short,path,shard,detail,row,docs=prepare_intake(req,index,ledger)
    else:
        m,short=next((m,v) for m in index['products'] for v in m['variants'] if str(v['sourceId'])==sid)
        path=ROOT/'data'/m['detailShard']
        shard=load(path)
        detail=next(v for v in shard['products'][m['id']]['variants'] if str(v['sourceId'])==sid)
        row=next(r for r in ledger['rows'] if r['sourceId']==sid)
    if preview:
        import json
        print(json.dumps({'expectedIdentity':identity(m,detail,short.get('label')),
                          'expectedRevision':short['mediaRevision']}))
        return
    if req['expectedRevision']!=short['mediaRevision'] or req['expectedIdentity']!=identity(m,detail,short.get('label')):
        raise ValueError('Stale visual review; recheck current variant')
    if not all(isinstance(req.get(k),str) and req[k].strip() for k in ('reviewer','evidence','reason')):
        raise ValueError('Missing review evidence')
    if req['view'] not in ('front-three-quarter','category-appropriate-full') or any(req.get(k) is not True for k in ('wholeProduct','closedOrNormal','allFramesExactVariant')):
        raise ValueError('Visual checks incomplete')
    paths=[]
    for frame in req['frames']:
        name=frame['path']
        if not re.fullmatch(r'assets/products/'+re.escape(sid)+r'/[\w.-]+\.(?:webp|jpe?g|png|avif)',name,re.I) or blob(ROOT/name)!=frame['gitBlobSha']:
            raise ValueError('Wrong source or file bytes: '+name)
        paths.append(name)
    if not paths:
        raise ValueError('A reviewed cover is required')
    old=dict(zip(row['galleryPaths'],row['galleryBlobs']))
    rejected=set(row.get('rejectedBlobs',[]))
    rejected.update(b for p,b in old.items() if p not in paths)
    restore=set(req.get('restoreRejected',[]))
    if restore and (not restore<=rejected or not restore<={f['gitBlobSha'] for f in req['frames']} or not req.get('ownerDecision','').strip()):
        raise ValueError('Reinstatement requires exact hashes and recorded owner decision')
    row['rejectedBlobs']=sorted(rejected-restore)
    row.setdefault('reviewHistory',[]).append({k:req[k] for k in ('reviewer','evidence','reason','expectedRevision','expectedIdentity','frames','restoreRejected','ownerDecision') if k in req})
    lock_gallery(row,detail,short,paths,req['view'])
    row.pop('manualReview',None)
    short.pop('mediaReviewHold',None)
    detail.pop('mediaReviewHold',None)
    row['normalPositionReview']={'coverBlob':row['decision']['gitBlobSha'],'result':'complete-assembled-normal'}
    shard['mediaRevision']=shard_revision(shard)
    for model in index['products']:
        if model['detailShard']==m['detailShard']:
            model['detailMediaRevision']=shard['mediaRevision']
    if req.get('approveIntake'):
        for old_model in legacy['products']:
            for v in old_model['variants']:
                if str(v['sourceId'])==sid:
                    for k in ('name','specs','article','supplierName','photoBankCode','axes','wholesalePrice','retailPrice','availability','isNew','attributes'):
                        if k in detail:
                            v[k]=detail[k]
    sync_legacy_media(legacy,{sid:detail})
    recount(index,ledger,load(POLICY))
    install({**docs,path:shard,index_path:index,AUDIT:ledger,legacy_path:legacy})


if __name__=='__main__':
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review',type=Path)
    parser.add_argument('--preview',action='store_true',help='Print the candidate identity and prior revision without writing')
    args=parser.parse_args()
    with writer_lock():
        review(load(args.review),args.preview)
