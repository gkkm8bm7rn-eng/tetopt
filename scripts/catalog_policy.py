"""Catalog media contract shared by review, import and the release gate."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'audits/full-catalog-media-2026-12-02.json'
POLICY = ROOT / 'data/catalog-policy.json'
MEDIA = ('images', 'primaryImage', 'localImageCount', 'primaryImageAudit', 'primaryImageStatus',
         'primaryImageVerified', 'primaryImageSourceId', 'primaryImageManifest', 'mediaRevision',
         'galleryVisuallyReviewed', 'mediaReviewHold')
IDENTITY = ('sourceId', 'name', 'specs', 'article', 'supplierName', 'photoBankCode', 'axes')


def load(path):
    return json.loads(path.read_bytes())


def save(path, doc):
    before = path.read_bytes() if path.exists() else b'{\n'
    pretty = before.startswith(b'{\n')
    data = json.dumps(doc, ensure_ascii=False, indent=2 if pretty else None,
                      separators=None if pretty else (',', ':'))
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(data + ('\n' if before.endswith(b'\n') else ''), encoding='utf8')
    tmp.replace(path)


def identity(model, variant, label):
    values = [model['id'], model['name'], label, *[variant.get(k) for k in IDENTITY]]
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def blob(path):
    data = path.read_bytes()
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def revision(values):
    return hashlib.sha256('\n'.join(values).encode()).hexdigest()[:20]


def shard_revision(shard):
    return revision(sorted(f"{v['sourceId']} {v['mediaRevision']} {v['primaryImage']}"
                           for m in shard['products'].values() for v in m['variants']))


def lock_gallery(row, variant, short, paths, view):
    blobs = [blob(ROOT / p) for p in paths]
    if len(set(blobs)) != len(blobs) or set(blobs).intersection(row.get('rejectedBlobs', [])):
        raise ValueError('Repeated or rejected photograph: ' + row['sourceId'])
    rev = revision([item for pair in zip(paths, blobs) for item in pair])
    decision = dict(status='approved-cover', selected=paths[0], gitBlobSha=blobs[0], view=view,
                    wholeProduct=True, sourceId=row['sourceId'])
    row.update(decision=decision, galleryReview='approved', galleryPaths=paths, galleryBlobs=blobs)
    variant.update(images=paths, primaryImage=paths[0], localImageCount=len(paths), mediaRevision=rev,
                   primaryImageVerified=True, primaryImageSourceId=int(row['sourceId']),
                   primaryImageStatus='visual-audit-2026-12-02', galleryVisuallyReviewed=True,
                   primaryImageManifest=AUDIT.relative_to(ROOT).as_posix(),
                   primaryImageAudit={k: decision[k] for k in ('gitBlobSha','view','wholeProduct')})
    short.update(primaryImage=paths[0], mediaRevision=rev)


def sync_legacy_media(legacy, variants):
    for model in legacy['products']:
        for v in model['variants']:
            actual = variants.get(str(v['sourceId']))
            if actual:
                for key in MEDIA:
                    if key in actual:
                        v[key] = actual[key]
                    else:
                        v.pop(key, None)
    all_rows = [v for m in legacy['products'] for v in m['variants']]
    from collections import Counter
    legacy['stats'].update(models=len(legacy['products']), variants=len(all_rows),
        verifiedPrimaryImages=sum(bool(v.get('primaryImageVerified')) for v in all_rows),
        unverifiedPrimaryImages=sum(not v.get('primaryImageVerified') for v in all_rows),
        localPhotoReferences=sum(len(v['images']) for v in all_rows),
        primaryImageStatus=dict(Counter(v.get('primaryImageStatus') for v in all_rows)),
        approvedPrimaryImages=sum(bool(v.get('primaryImageVerified')) and not v.get('mediaReviewHold') for v in all_rows),
        primaryImagesNeedingSearch=sum(v.get('primaryImageStatus')=='needs-photo-search' for v in all_rows))
    legacy['validation'] = {
        'allSourceIdsUnique':len({v['sourceId'] for v in all_rows})==len(all_rows),
        'allImagePathsLocal':all(p.startswith('assets/products/') for v in all_rows for p in v['images']),
        'allReferencedImagesExist':all((ROOT/p).is_file() for v in all_rows for p in v['images']),
        'primaryImagesPresent':all(v.get('primaryImage') for v in all_rows if not v.get('mediaReviewHold')),
        'verifiedOrCuratedPrimaryImages':sum(bool(v.get('primaryImageVerified')) for v in all_rows),
        'primaryImageIsFirstGalleryImage':all(v['images'] and v['primaryImage']==v['images'][0] for v in all_rows if not v.get('mediaReviewHold')),
    }



def validate():
    import subprocess
    import sys
    subprocess.run([sys.executable, str(ROOT/'scripts/audit-catalog-media.py'), '--gate'], check=True)



def require_historical_checkout():
    app = ROOT / 'app.js'
    if (ROOT / 'data/current-public-release.json').exists() or (app.exists() and 'data/releases/' in app.read_text(encoding='utf-8')):
        raise RuntimeError('RELEASE BLOCKED: legacy catalog writer cannot modify a versioned release checkout')

def install(documents):
    """Call inside writer_lock. Invalid candidates leave the prior files intact."""
    require_historical_checkout()
    before = {p: p.read_bytes() if p.exists() else None for p in documents}
    try:
        for path, data in documents.items():
            save(path, data)
        validate()
    except BaseException:
        for p, original in before.items():
            if original is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(original)
        raise


from contextlib import contextmanager


@contextmanager
def writer_lock():
    require_historical_checkout()
    import fcntl
    import tempfile
    key = hashlib.sha256(str(ROOT).encode()).hexdigest()
    with (Path(tempfile.gettempdir()) / ('tetopt-' + key + '.lock')).open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        validate()
        yield


def recount(index, ledger, rules):
    variants = [v for m in index['products'] for v in m['variants']]
    index['stats'].update(models=len(index['products']), variants=len(variants),
        dualAxisVariants=sum(bool(v.get('axes',{}).get('soft') and v.get('axes',{}).get('hard')) for v in variants))
    ledger.update(models=len(index['products']), variants=len(variants),
        approvedCovers=sum(r['decision']['status']=='approved-cover' for r in ledger['rows']),
        completedGalleryReviews=sum(r['galleryReview']=='approved' for r in ledger['rows']),
        currentGalleryReferences=sum(len(r['galleryPaths']) for r in ledger['rows']),
        visibleVariants=sum(not v.get('mediaReviewHold') and str(v['sourceId']) not in rules['aliases'] for v in variants),
        publicationReady=all(r['decision']['status']=='approved-cover' and r['galleryReview']=='approved' and not r.get('releaseHold') for r in ledger['rows']))
