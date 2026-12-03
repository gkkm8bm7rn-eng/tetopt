#!/usr/bin/env python3
"""Read-only inventory and release gate for the full-catalog photo audit.
Run from any directory: python scripts/audit-catalog-media.py
Optional --html DIR creates review sheets OUTSIDE the checkout.
No production writes. A nonzero exit from --gate blocks publication.
"""
import argparse, hashlib, html, json, re
from collections import Counter
import catalog_policy as policy
from catalog_articles import verify_bindings
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'audits/full-catalog-media-2026-12-02.json'
# Owner-authorized 2026-12-03: publish ONLY these exact variants as hidden,
# never approve their media. All hold-isolation and identity checks still apply.
# Remove an entry after genuine visual approval; this is not a general bypass.
APPROVED_HIDDEN_RELEASE = {
    '1757': ('26162', '83842d563173193e7cb33f4bdf32d1ae254eef69d9926ccefd206db0b804a179'),
    '1759': ('26159', '437dc5354179e3c19a4958b03c34843a5845cf55c96cf80abf7a9a06d90c01f7'),
    '1760': ('26160', '6a184f4f5ce50f63d972d35f0027b309f04d99b49aebf9eced332c415d5833ea'),
}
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
        if data.get('mediaRevision') != revision(sorted(parts)):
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
        if product.get('name') != detail['name'] or product['variantCount'] != len(product['variants']) or detail['variantCount'] != len(detail['variants']):
            raise ValueError('Stale model name/count ' + product['id'])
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
            for field in ('primaryImage', 'mediaRevision', 'article', 'specs', 'supplierName', 'axes', 'wholesalePrice', 'retailPrice', 'availability', 'mediaReviewHold'):
                if v.get(field) != variant.get(field):
                    raise ValueError('Index/detail mismatch ' + sid + ' ' + field)
            images = v.get('images', [])
            if (not v.get('mediaReviewHold') and (not images or images[0] != v['primaryImage'])
                    or len(images) != len(set(images)) or len(images) != v.get('localImageCount')):
                raise ValueError('Invalid gallery order, count or repeated path ' + sid)
            folder = ROOT / 'assets/products' / sid
            files = sorted(p.relative_to(ROOT).as_posix() for p in folder.iterdir()
                           if p.is_file() and own(p.relative_to(ROOT).as_posix(), sid)) if folder.is_dir() else []
            yield dict(identity=policy.identity(product,v,variant.get('label')), reviewed=v.get('galleryVisuallyReviewed') is True, sourceId=sid,
                       productId=product['id'], name=product['name'], specs=variant.get('specs', ''),
                       article=variant.get('article'), primary=v['primaryImage'], images=images,
                       localFiles=files, foreign=[p for p in images if not own(p, sid)],
                       missing=[p for p in images if not (ROOT / p).is_file()], variant=v)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--html', type=Path)
    parser.add_argument('--gate', action='store_true')
    parser.add_argument('--release', action='store_true', help='Require resolution of every manual hold except exact owner-authorized hidden variants')
    args = parser.parse_args()
    rows = list(inventory())
    manifest = read(AUDIT)
    decisions = {r['sourceId']: r for r in manifest['rows']}
    if len(decisions) != len(manifest['rows']):
        raise ValueError('Duplicate audit ID')
    rules = policy.load(policy.POLICY)
    retired = set(rules['removedSourceIds'] + rules['retiredDuplicates'])
    groups = {k:set(v) for k,v in rules['protectedGroups'].items()}
    public = {r['sourceId'] for r in rows if r['sourceId'] not in rules['aliases'] and not r['variant'].get('mediaReviewHold')}
    failures = verify_bindings(rows, rules)
    for group, expected in groups.items():
        if {int(r['sourceId']) for r in rows if r['productId']==group} != expected:
            failures.append((group,'protected group membership changed'))
    if not {str(n) for n in rules['aliases'].values()} <= public:
        failures.append(('aliases','unavailable canonical target'))
    categories = read(ROOT/'data/category-assignments.json')['assignments']
    if any(str(i) in categories for i in retired):
        failures.append(('categories','retired variant'))
    legacy = read(ROOT/'catalog.json')
    active = {r['sourceId']:r for r in rows}
    for model in legacy['products']:
        for v in model['variants']:
            sid = str(v['sourceId'])
            if int(sid) in retired or model['id'] in rules['removedModels'] or str(v.get('article')) in rules['excludedArticles']:
                failures.append((sid,'excluded legacy record'))
            if any(not (ROOT/p).is_file() or not own(p,sid) for p in v.get('images',[])):
                failures.append((sid,'broken legacy gallery'))
            if v.get('mediaReviewHold') and (v.get('images') or v.get('primaryImage') or v.get('primaryImageVerified')):
                failures.append((sid,'held legacy record exposes media'))
            if sid in active and any(v.get(k)!=active[sid]['variant'].get(k) for k in policy.MEDIA):
                failures.append((sid,'legacy media diverged'))
    index = read(ROOT/'data/catalog-index.json')
    if index['schemaVersion']!=4 or index['stats']['models']!=len(index['products']) or index['stats']['variants']!=len(rows):
        failures.append(('index','stale schema or totals'))
    archived = rules.get('archivedVariants', {})
    if not set(archived) <= set(map(str, rules['removedSourceIds'])):
        failures.append(('archive','archived variant is not excluded'))
    for i in rules['removedSourceIds']:
        sid = str(i)
        if sid in archived:
            doc = read(ROOT / archived[sid])
            if (doc.get('status') != 'archived' or doc.get('sourceIds') != [i]
                    or not set(doc.get('articles', [])) <= set(rules['excludedArticles'])
                    or not doc.get('photoBlobs')
                    or any(not own(f['path'],sid) or not (ROOT/f['path']).is_file()
                           or gitsha(ROOT/f['path']) != f['gitBlobSha'] for f in doc['photoBlobs'])):
                failures.append((sid,'archived record or archived images invalid'))
        elif any((ROOT/'assets/products'/sid).glob('*')):
            failures.append((sid,'removed product assets remain'))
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
        if int(sid) in retired or r['productId'] in rules['removedModels'] or any(str(v.get(k)) in rules['excludedArticles'] for k in ('article','photoBankCode')):
            failures.append((sid,'excluded item'))
        if record.get('identitySha256') != r['identity']:
            failures.append((sid,'identity or variant label changed; fresh visual approval required'))
        if record.get('manualReview') or v.get('mediaReviewHold'):
            if not (record.get('manualReview',{}).get('reason') and v.get('mediaReviewHold') is True
                    and not r['images'] and not r['primary'] and not r['reviewed']
                    and not v.get('primaryImageVerified') and record.get('galleryReview')=='pending'
                    and status=='manual-review' and record.get('galleryPaths')==[] and record.get('galleryBlobs')==[]
                    and v.get('mediaRevision')==revision([])):
                failures.append((sid,'manual hold leaked images or retained approval'))
            if args.release:
                approved_hidden = (APPROVED_HIDDEN_RELEASE.get(sid) == (str(r['article']), r['identity'])
                                   and sid not in public and v.get('mediaReviewHold') is True)
                if not approved_hidden:
                    failures.append((sid,'manual review required'))
                else:
                    print(sid, 'owner-authorized hidden release exception; visual review still pending')
            continue
        inspected = record.get('normalPositionReview')
        needs_position = re.search(r'шкаф|комод|тумб|буфет|сервант|витрин|секрет[её]р|бюро|кухонный остров|стол письменный|сундук|раздвиж|раскладн',r['name']+' '+r['specs'],re.I)
        needs_position = needs_position or bool(set(categories.get(sid,[])) & {'7','8','16'})
        if (inspected or needs_position) and (not inspected or inspected.get('coverBlob')!=d.get('gitBlobSha') or inspected.get('result')!='complete-assembled-normal'):
            failures.append((sid,'normal/closed position requires visual review'))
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
        if set(blobs).intersection(record.get('rejectedBlobs',[])):
            failures.append((sid,'rejected image content returned'))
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
                  visibleVariants=len(public), currentGalleryReferences=refs, approvedCovers=counts['approved-cover'],
                  completedGalleryReviews=sum(r.get('galleryReview') == 'approved' for r in decisions.values()))
    actual['publicationReady'] = actual['approvedCovers']==len(rows) and actual['completedGalleryReviews']==len(rows) and not any(r.get('releaseHold') for r in decisions.values())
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
    if (args.gate or args.release) and failures:
        for sid,reason in failures[:20]: print(sid,reason)
        raise SystemExit(1)
if __name__=='__main__': main()
