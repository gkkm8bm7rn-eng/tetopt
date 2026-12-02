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
def revision(fields):
    return hashlib.sha256('\n'.join(fields).encode()).hexdigest()[:20]

def inventory():
    index = read(ROOT / 'data/catalog-index.json')
    shards = {}
    locations = {}
    for file in sorted((ROOT / 'data/details').glob('*.json')):
        shard = file.relative_to(ROOT / 'data').as_posix()
        data = read(file)
        shards[shard] = data
        parts = []
        for pid, detail in data['products'].items():
            if pid in locations or pid != detail['id']:
                raise ValueError('Duplicate or mismatched detail model ' + pid)
            locations[pid] = shard
            for v in detail['variants']:
                parts.append(f"{v['sourceId']} {v.get('mediaRevision', '')} {v['primaryImage']}")
        if data.get('mediaRevision') != revision(parts):
            raise ValueError('Stale detail shard revision ' + shard)
    products = index['products']
    if (len(products) != len(locations)
            or {p['id']: p['detailShard'] for p in products} != locations):
        raise ValueError('Index/detail model set mismatch')

    seen = set()
    for product in products:
        shard = shards[locations[product['id']]]
        if product.get('detailMediaRevision') != shard['mediaRevision']:
            raise ValueError('Index/detail shard revision mismatch ' + product['id'])
        detail = shard['products'][product['id']]
        variants = {str(v['sourceId']): v for v in detail['variants']}
        if (len(variants) != len(detail['variants'])
                or len(variants) != len(product['variants'])
                or set(variants) != {str(v['sourceId']) for v in product['variants']}):
            raise ValueError('Index/detail variant set mismatch ' + product['id'])
        for variant in product['variants']:
            sid = str(variant['sourceId'])
            if sid in seen:
                raise ValueError('Duplicate source ID ' + sid)
            seen.add(sid)
            v = variants[sid]
            for field in ('primaryImage', 'mediaRevision', 'article', 'specs'):
                if v.get(field) != variant.get(field):
                    raise ValueError('Index/detail mismatch ' + sid + ' ' + field)
            images = v.get('images', [])
            if (not images or images[0] != v['primaryImage']
                    or len(images) != len(set(images)) or len(images) != v.get('localImageCount')):
                raise ValueError('Invalid gallery order, count or repeated path ' + sid)
            folder = ROOT / 'assets/products' / sid
            files = sorted(p.relative_to(ROOT).as_posix() for p in folder.iterdir()
                           if p.is_file() and own(p.relative_to(ROOT).as_posix(), sid)) if folder.is_dir() else []
            yield dict(reviewed=v.get('galleryVisuallyReviewed') is True, sourceId=sid,
                       productId=product['id'], name=product['name'], specs=variant.get('specs', ''),
                       article=variant.get('article'), primary=v['primaryImage'], images=images,
                       localFiles=files, foreign=[p for p in images if not own(p, sid)],
                       missing=[p for p in images if not (ROOT / p).is_file()], variant=v)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--html', type=Path)
    parser.add_argument('--gate', action='store_true')
    args = parser.parse_args()
    rows = list(inventory())
    manifest = read(AUDIT)
    decisions = {r['sourceId']: r for r in manifest['rows']}
    if len(decisions) != len(manifest['rows']):
        raise ValueError('Duplicate audit ID')
    failures = []
    counts = Counter()
    for r in rows:
        sid = r['sourceId']
        record = decisions.get(sid, {})
        v = r['variant']
        d = record.get('decision', {})
        status = d.get('status', 'pending-visual-review')
        counts[status] += 1
        if not record or record.get('productId') != r['productId']:
            failures.append((sid, 'missing/stale review'))
        if any(record.get(k) != r[k] for k in ('article', 'specs', 'name')):
            failures.append((sid, 'variant identity changed'))
        hold = record.get('releaseHold')
        if hold:
            failures.append((sid, hold['status']))
            article = hold.get('supplierArticle')
            if article and (str(v.get('photoBankCode')) != article
                            or (v.get('article') and str(v['article']) != article)):
                failures.append((sid, 'supplier article changed during grouping review'))
        if r['foreign'] or r['missing']:
            failures.append((sid, 'foreign or missing gallery references'))
            continue
        paths = r['images']
        blobs = [gitsha(ROOT / path) for path in paths]
        if len(set(blobs)) != len(blobs):
            failures.append((sid, 'duplicate gallery content'))
        if revision([item for pair in zip(paths, blobs) for item in pair]) != v.get('mediaRevision'):
            failures.append((sid, 'stale image revision'))
        if status != 'approved-cover':
            failures.append((sid, status))
            if v.get('primaryImageVerified') is True:
                failures.append((sid, 'unapproved cover marked verified'))
        else:
            if not (d.get('sourceId') == sid and d.get('wholeProduct') is True
                    and d.get('view') in ('front-three-quarter', 'category-appropriate-full')
                    and d.get('selected') == r['primary'] and d.get('gitBlobSha') == blobs[0]):
                failures.append((sid, 'invalid or stale cover approval'))
            embedded = v.get('primaryImageAudit')
            if (v.get('primaryImageVerified') is not True or str(v.get('primaryImageSourceId')) != sid
                    or v.get('primaryImageManifest') != AUDIT.relative_to(ROOT).as_posix()
                    or v.get('primaryImageStatus') != 'visual-audit-2026-12-02'
                    or (embedded is not None and any(embedded.get(k) != d.get(k)
                        for k in ('gitBlobSha', 'view', 'wholeProduct')))):
                failures.append((sid, 'cover metadata disagrees with approval'))
        if record.get('galleryReview') != 'approved':
            failures.append((sid, 'gallery not approved'))
        elif not r['reviewed'] or paths != record.get('galleryPaths') or blobs != record.get('galleryBlobs'):
            failures.append((sid, 'gallery order or bytes changed'))
        exception = record.get('supplierException', {})
        if exception.get('status') == 'awaiting-supplier':
            if (status != 'supplier-confirmation-required' or record.get('galleryReview') == 'approved'
                    or r['reviewed'] or paths != [exception.get('displayPlaceholder')]
                    or blobs != [exception.get('placeholderGitBlobSha')]
                    or exception.get('rejectedGitBlobSha') in blobs):
                failures.append((sid, 'supplier exception exposed or approved an unconfirmed image'))

    refs = sum(len(r['images']) for r in rows)
    if set(decisions) != {r['sourceId'] for r in rows}:
        failures.append(('catalog', 'coverage mismatch'))
    actual = dict(models=len({r['productId'] for r in rows}), variants=len(rows),
                  currentGalleryReferences=refs, approvedCovers=counts['approved-cover'],
                  completedGalleryReviews=sum(r.get('galleryReview') == 'approved' for r in decisions.values()))
    if any(manifest.get(k) != value for k, value in actual.items()):
        failures.append(('catalog', 'stale audit totals'))
    print(json.dumps({'variants':len(rows),'galleryReferences':refs,'statuses':counts,'blockingIssues':len(failures)},ensure_ascii=False))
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
