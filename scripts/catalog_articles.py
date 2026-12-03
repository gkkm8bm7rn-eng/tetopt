"""Evidence-backed supplier article bindings, independent of visual approval."""
import hashlib
import re
from catalog_policy import ROOT, load

def normalize(value):
    text = re.sub(r'[×xх](?=\s*\d)', 'х', str(value or '').lower().replace('ё','е'))
    return ''.join(c for c in text if c.isalnum())

def name_specs_digest(name, specs):
    return hashlib.sha256((normalize(name)+'|'+normalize(specs)).encode()).hexdigest()

def read_bindings():
    result = {}
    articles = set()
    for path in sorted((ROOT/'audits').glob('article-bindings-*.json')):
        doc = load(path)
        if doc.get('schemaVersion') != 1:
            raise ValueError('Unknown article binding schema: '+str(path))
        for b in doc['bindings']:
            sid, article = str(b['sourceId']), str(b['article'])
            source = doc['sources'][b['source']]
            if (not sid.isdecimal() or not article.isdecimal() or sid in result or article in articles
                    or not isinstance(b['sourceRow'],int) or b['sourceRow'] < 2
                    or not re.fullmatch(r'[0-9a-f]{64}',source['sha256'])
                    or not re.fullmatch(r'[0-9a-f]{64}',b['oldIdentity'])
                    or not re.fullmatch(r'[0-9a-f]{64}',b['newIdentity'])
                    or not re.fullmatch(r'[0-9a-f]{64}',b['normalizedNameSpecsSha256'])
                    or not re.fullmatch(r'[0-9a-f]{16}',b['sourceHashPrefix'])
                    or not b['normalizedNameSpecsSha256'].startswith(b['sourceHashPrefix'])):
                raise ValueError('Invalid or duplicate article binding: '+sid)
            result[sid] = b
            articles.add(article)
    return result

def article_only_change(before, after, binding):
    """The established visual review is unchanged, only an absent article is filled."""
    if not binding or not before or before.get('article') or not after.get('article'):
        return False
    if (str(after['article']) != str(binding['article'])
            or before.get('identitySha256') != binding['oldIdentity']
            or after.get('identitySha256') != binding['newIdentity']
            or before.get('productId') != binding['modelId']):
        return False
    ignored = {'article','identitySha256'}
    return {k:v for k,v in before.items() if k not in ignored} == {k:v for k,v in after.items() if k not in ignored}

def verify_bindings(rows, rules):
    failures = []
    by_id = {r['sourceId']:r for r in rows}
    articles = {}
    retired = set(map(str,rules['removedSourceIds']+rules['retiredDuplicates']))
    for r in rows:
        sid, article = r['sourceId'], r.get('article')
        if not article or sid in rules['aliases'] or r['variant'].get('mediaReviewHold'):
            continue
        article = str(article)
        if article in articles:
            failures.append((sid,'duplicate visible supplier article '+article+' (also '+articles[article]+')'))
        articles[article] = sid
    for sid,b in read_bindings().items():
        if sid in retired:
            continue
        r = by_id.get(sid)
        if not r or str(r.get('article')) != str(b['article']):
            failures.append((sid,'confirmed supplier article lost or changed'))
            continue
        if r['identity'] == b['newIdentity']:
            name = r['variant'].get('supplierName') or r['name']
            if name_specs_digest(name,r['specs']) != b['normalizedNameSpecsSha256']:
                failures.append((sid,'article evidence no longer matches identity'))
    return failures
