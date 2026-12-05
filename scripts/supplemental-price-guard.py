#!/usr/bin/env python3
"""Preserve confirmed supplemental supplier price inputs during monthly imports.
The registry is private; only active, identity-verified items are overlaid.
Pending media is never approval. New conflicting monthly observations are held.
"""
import copy, json, hashlib, re
from collections import defaultdict
from decimal import Decimal, InvalidOperation

def norm(v):return ' '.join(str(v or '').casefold().replace('ё','е').split())
def money(v):
    if v is None or str(v).strip()=='':return None
    n=Decimal(str(v).replace(' ','').replace('\u00a0','').replace(',','.'))
    if not n.is_finite() or n<0:raise ValueError('Invalid price observation')
    return None if n==0 else format(n.normalize(),'f')
def signature(r):
    if r.get('inputError'):raise ValueError('Input error')
    return [norm(r.get('name')),norm(r.get('specs'))]+[money(r.get(k)) for k in ('wholesale','wholesalePromo','retail','retailPromo')]
def digest(r):return hashlib.sha256(json.dumps(signature(r),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def by_article(rows):
    by=defaultdict(list)
    for r in rows:
        a=str(r.get('article') or '').strip().split('.')[0]
        if re.fullmatch(r'[0-9]+',a):by[a].append(r)
    return by

def make_registry(intake,monthly):
    """The supplemental packet has already been checked against the exact XLSX."""
    monthly_by=by_article(monthly); records={};ids=set()
    for e in intake['records']:
        a=str(e['article']); sid=e['reservedSourceId']
        if a in records or sid in ids:raise ValueError('Duplicate supplemental identity')
        ids.add(sid)
        if e['wholesalePriceStatus']!='owner-confirmed-supplier-input-markup-applied-once':raise ValueError('Price basis unconfirmed')
        row={'article':a,'name':e['name'],'specs':e['specs'],'wholesale':str(e['listedWholesale']),'retail':str(e['retailReference']),'wholesalePromo':None,'retailPromo':None,'row':e['sourceRow'],'availability':None}
        sig=signature(row); old=monthly_by[a]
        if len(old)>1 or (old and signature(old[0])[:2]!=sig[:2]):raise ValueError('Conflicting baseline row')
        records[a]={'sourceId':sid,'sourceRow':row,'baselineMonthlyObservation':digest(old[0]) if old else None,'status':'pending-media-and-integration'}
    return {'schemaVersion':1,'kind':'private-supplemental-price-registry','sourceSha256':intake['sourceSha256'],'records':records}

def overlay(rows,registry,active_records,aliases=None):
    """Return effective rows and private conflict report. Do not edit any input.
    Only items actually present in the visible master can get an override.
    If a newer monthly input differs from both the known old input and the
    supplement, omit it from price updates, preserving current prices.
    Pending items remain in ordinary intake review. No stock value invented.
    """
    if registry.get('schemaVersion')!=1 or registry.get('kind')!='private-supplemental-price-registry':raise ValueError('Invalid registry')
    aliases=set(map(str,aliases or {}));by=by_article(rows);current=by_article(active_records)
    replacements={};report={'overlaid':[],'conflicts':[],'pending':[]}
    for a,e in registry['records'].items():
        if not re.fullmatch(r'[0-9]+',a):raise ValueError('Invalid registry article')
        src=e['sourceRow'];expected=signature(src)
        if src['article']!=a:raise ValueError('Inconsistent registry article')
        hits=current[a]
        if not hits:report['pending'].append(a);continue
        if len(hits)!=1 or hits[0]['sourceId']!=e['sourceId'] or str(hits[0]['sourceId']) in aliases or hits[0].get('mediaReviewHold'):
            raise ValueError('Supplemental identity not uniquely visible: '+a)
        v=hits[0]; names={norm(v.get(k)) for k in ('name','supplierName','modelName')}
        if expected[0] not in names or expected[1]!=norm(v.get('specs')):raise ValueError('Supplemental identity changed: '+a)
        monthly=by[a]; known={digest(src),e.get('baselineMonthlyObservation')}
        try: conflict=len(monthly)>1 or bool(monthly and digest(monthly[0]) not in known)
        except (ValueError,InvalidOperation):conflict=True
        if conflict:
            replacements[a]=None;report['conflicts'].append({'article':a,'reason':'New or ambiguous monthly supplier input; retain last approved prices pending review'});continue
        # Preserve current verified stock; the supplement does not supply current quantity.
        effective=copy.deepcopy(src);effective['availability']=None
        if monthly:effective['row']=monthly[0].get('row')
        replacements[a]=effective;report['overlaid'].append({'article':a,'basis':'confirmed supplemental supplier input'})
    out=[];seen=set()
    for r in rows:
        a=str(r.get('article') or '').strip().split('.')[0]
        if a not in replacements:out.append(copy.deepcopy(r));continue
        if a not in seen and replacements[a] is not None:out.append(copy.deepcopy(replacements[a]))
        seen.add(a)
    for a,r in replacements.items():
        if a not in seen and r is not None:out.append(copy.deepcopy(r))
    return out,report

def self_test():
    src={'article':'10','name':'Chair','specs':'red','wholesale':'100','retail':'300','wholesalePromo':None,'retailPromo':None,'row':2,'availability':None}
    old=dict(src,wholesale='80');entry={'sourceId':5,'sourceRow':src,'baselineMonthlyObservation':digest(old),'status':'pending-media-and-integration'}
    reg={'schemaVersion':1,'kind':'private-supplemental-price-registry','records':{'10':entry}}
    active=[{'article':'10','sourceId':5,'supplierName':'Chair','specs':'red'}]
    for rows in ([old],[],[src]):
        got,r=overlay(rows,reg,active);assert got==[src] and len(r['overlaid'])==1
        assert overlay(got,reg,active)[0]==got
    assert overlay([old],reg,[])[0]==[old]
    assert overlay([dict(old,wholesale='90')],reg,active)[0]==[]
    assert overlay([dict(old,specs='blue')],reg,active)[1]['conflicts']
    assert overlay([old,old],reg,active)[1]['conflicts']
    try:overlay([old],reg,[dict(active[0],sourceId=6)])
    except ValueError:pass
    else:raise AssertionError('Changed ID accepted')
    print('PASS: supplemental source, pending isolation, conflict hold, identity and repeat protection')
if __name__=='__main__':self_test()
