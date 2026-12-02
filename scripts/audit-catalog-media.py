#!/usr/bin/env python3
"""Read-only inventory and release gate for the full-catalog photo audit.
Run from any directory: python scripts/audit-catalog-media.py
Optional --html DIR creates review sheets OUTSIDE the checkout.
No production writes. A nonzero exit from --gate blocks publication.
"""
import argparse, hashlib, html, json, re
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'audits/full-catalog-media-2026-12-02.json'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def gitsha(p):
    b = p.read_bytes()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+bytes([0])+b).hexdigest()
def own(path, sid):
    return bool(re.fullmatch(r'assets/products/'+re.escape(sid)+r'/[^/]+\.(?:webp|png|jpe?g|avif)',path,re.I))
def inventory():
    index = read(ROOT/'data/catalog-index.json')
    shards = {}
    seen = set()
    for product in index['products']:
        shard = product['detailShard']
        if shard not in shards: shards[shard]=read(ROOT/'data'/shard)
        detail = shards[shard]['products'][product['id']]
        variants = {str(v['sourceId']):v for v in detail['variants']}
        if (len(variants)!=len(detail['variants']) or set(variants)!={str(v['sourceId']) for v in product['variants']}):
            raise ValueError('Index/detail variant set mismatch '+product['id'])
        for variant in product['variants']:
            sid=str(variant['sourceId'])
            if sid in seen: raise ValueError('Duplicate source ID '+sid)
            seen.add(sid)
            v=variants[sid]
            if v['primaryImage']!=variant['primaryImage']: raise ValueError('Index/detail mismatch '+sid)
            images=v.get('images',[])
            if v['primaryImage'] not in images: raise ValueError('Primary absent from gallery '+sid)
            folder=ROOT/'assets/products'/sid
            files=sorted(p.relative_to(ROOT).as_posix() for p in folder.iterdir() if p.is_file() and own(p.relative_to(ROOT).as_posix(),sid)) if folder.is_dir() else []
            yield dict(reviewed=v.get('galleryVisuallyReviewed') is True,sourceId=sid,productId=product['id'],name=product['name'],specs=variant.get('specs',''),article=variant.get('article'),primary=v['primaryImage'],images=images,localFiles=files,foreign=[p for p in images if not own(p,sid)],missing=[p for p in images if not (ROOT/p).is_file()])
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--html',type=Path)
    parser.add_argument('--gate',action='store_true')
    args=parser.parse_args()
    rows=list(inventory()); manifest=read(AUDIT)
    decisions={r['sourceId']:r for r in manifest['rows']}
    if len(decisions)!=len(manifest['rows']): raise ValueError('Duplicate audit ID')
    failures=[]; counts=Counter()
    for r in rows:
        sid=r['sourceId']; record=decisions.get(sid,{})
        d=record.get('decision',{}); status=d.get('status','pending-visual-review'); counts[status]+=1
        if not record or record.get('productId')!=r['productId']: failures.append((sid,'missing/stale review'))
        if status!='approved-cover': failures.append((sid,status))
        elif not (d.get('wholeProduct') is True and d.get('view') in ('front-three-quarter','category-appropriate-full') and d.get('selected')==r['primary'] and own(r['primary'],sid) and (ROOT/r['primary']).is_file() and gitsha(ROOT/r['primary'])==d.get('gitBlobSha')):
            failures.append((sid,'invalid or stale cover approval'))
        if record.get('galleryReview')!='approved':
            failures.append((sid,'gallery not approved'))
        else:
            paths=r['images']
            if not r['reviewed'] or paths!=record.get('galleryPaths') or paths[0]!=r['primary']:
                failures.append((sid,'gallery order/cover changed'))
            if not r['foreign'] and not r['missing']:
                blobs=[gitsha(ROOT/p) for p in paths]
                if blobs!=record.get('galleryBlobs') or len(blobs)!=len(set(blobs)):
                    failures.append((sid,'gallery bytes changed or duplicate image'))
            if any(record.get(k)!=r[k] for k in ('article','specs','name')):
                failures.append((sid,'variant identity changed'))
        if r['foreign'] or r['missing']: failures.append((sid,'foreign or missing gallery references'))
    if set(decisions)!={r['sourceId'] for r in rows}: failures.append(('catalog','coverage mismatch'))
    print(json.dumps({'variants':len(rows),'galleryReferences':sum(len(r['images']) for r in rows),'statuses':counts,'blockingIssues':len(failures)},ensure_ascii=False))
    if args.html:
        out=args.html.resolve()
        if out==ROOT or ROOT in out.parents: raise ValueError('Review sheets must be outside the repository')
        out.mkdir(parents=True,exist_ok=True)
        for start in range(0,len(rows),24):
            blocks=[]
            for r in rows[start:start+24]:
                figures=[]
                for path in dict.fromkeys(r['images']+r['localFiles']):
                    p=(ROOT/path).resolve()
                    if ROOT not in p.parents: continue
                    label=('PRIMARY · ' if path==r['primary'] else '')+path
                    figures.append('<figure><a href="'+html.escape(p.as_uri(),quote=True)+'"><img loading="lazy" src="'+html.escape(p.as_uri(),quote=True)+'"></a><figcaption>'+html.escape(label)+'</figcaption></figure>')
                blocks.append('<section><h2>'+html.escape(r['sourceId']+' · '+r['name'])+'</h2><p>'+html.escape(str(r['article'])+' · '+r['specs'])+'</p><div>'+''.join(figures)+'</div></section>')
            (out/f'batch-{start//24+1:03}.html').write_text('<meta charset="utf-8"><style>body{font:15px system-ui;margin:20px}section{border-bottom:1px solid #999;padding:12px}section div{display:flex;flex-wrap:wrap;gap:12px}figure{margin:0;width:180px}img{width:180px;height:180px;object-fit:contain;background:#fff}figcaption{overflow-wrap:anywhere;font-size:12px}</style>'+''.join(blocks),encoding='utf-8')
        (out/'inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.gate and failures:
        for sid,reason in failures[:20]: print(sid,reason)
        raise SystemExit(1)
if __name__=='__main__': main()
