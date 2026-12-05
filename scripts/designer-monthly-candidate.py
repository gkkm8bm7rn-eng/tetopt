#!/usr/bin/env python3
"""Independent designer price projection from the private supplier workbook.
Does not read wholesale prices or overwrite designer assortment. No deployment.
"""
import argparse, copy, json, runpy
from collections import Counter, defaultdict
from pathlib import Path
from catalog_policy import ROOT, load
INTAKE=runpy.run_path(str(ROOT/'scripts/monthly-price-intake.py'))
FIELDS=('retailPrice','designerPrice','designerDiscountPercent')
def prepare(index,shards,rows,rules,hidden):
    out=copy.deepcopy(index); details=copy.deepcopy(shards); records={}; by_article=defaultdict(list)
    expected=defaultdict(set)
    for m in out['products']:
        path=m['detailShard']; expected[path].add(m['id']); d=details[path]['products'][m['id']]
        if m['name']!=d['name'] or m['id']!=d['id'] or m['variantCount']!=len(m['variants']) or d['variantCount']!=len(d['variants']):
            raise ValueError('Stale designer model metadata: '+m['id'])
        ds={str(v['sourceId']):v for v in d['variants']}
        if len(ds)!=len(d['variants']) or set(ds)!={str(v['sourceId']) for v in m['variants']}:
            raise ValueError('Stale designer variant membership: '+m['id'])
        for v in m['variants']:
            sid=str(v['sourceId']); f=ds[sid]
            if sid in records: raise ValueError('Duplicate designer ID')
            records[sid]=(v,f)
            if v.get('article'): by_article[str(v['article'])].append(sid)
    if set(expected)!=set(details) or any(set(details[p]['products'])!=s for p,s in expected.items()):
        raise ValueError('Unmatched designer detail models')
    parsed=[]; counts=Counter()
    for row in rows:
        if INTAKE['packaging_row'](row): continue
        try: a=INTAKE['article'](row.get('article'))
        except ValueError: a=None
        if a: counts[a]+=1
        parsed.append((a,row))
    report={'applied':[],'review':[],'unmatched':[],'excluded':[],'priorPriceMismatch':[]}
    for a,r in parsed:
        if a in rules['designerExcludedArticles']:
            report['excluded'].append(a);continue
        if not a or counts[a]!=1 or r.get('inputError'):
            report['review'].append({'article':a,'reason':'invalid or ambiguous workbook row'});continue
        hits=by_article.get(a,[])
        if not hits:
            report['unmatched'].append(a);continue
        if len(hits)!=1 or hits[0] in hidden:
            report['review'].append({'article':a,'reason':'duplicate or hidden designer record'});continue
        sid=hits[0];v,f=records[sid];n=INTAKE['norm']
        names=[f.get('name'),f.get('supplierName'),v.get('supplierName')]
        if str(f.get('article') or '')!=a or not n(r.get('name')) or not n(r.get('specs')) or n(f.get('specs'))!=n(r['specs']) or n(v.get('specs'))!=n(r['specs']) or not names[0] or any(n(x)!=n(r['name']) for x in names if x) or f.get('mediaReviewHold') or v.get('mediaReviewHold'):
            report['review'].append({'article':a,'reason':'designer identity mismatch or media hold'});continue
        try: price=INTAKE['calculate_designer'](r,rules)
        except ValueError as exc:
            report['review'].append({'article':a,'reason':str(exc)});continue
        retail=price['referenceRetail']; final=price['price']; values=dict(retailPrice=retail,designerPrice=final,designerDiscountPercent=(200*(retail-final)+retail)//(2*retail))
        if any(v.get(k)!=f.get(k) for k in FIELDS):report['priorPriceMismatch'].append(sid)
        v.update(values);f.update(values);report['applied'].append({'sourceId':sid,'article':a,'price':final,'referenceRetail':retail})
    accepted={x['sourceId'] for x in report['applied']}
    def fixed(idx,docs):
        idx=copy.deepcopy(idx);docs=copy.deepcopy(docs)
        for m in idx['products']:
            for v in m['variants']:
                if str(v['sourceId']) in accepted:
                    f=next(x for x in docs[m['detailShard']]['products'][m['id']]['variants'] if x['sourceId']==v['sourceId'])
                    for k in FIELDS:v.pop(k,None);f.pop(k,None)
        return idx,docs
    if fixed(index,shards)!=fixed(out,details):raise ValueError('Unexpected designer structural or other field change')
    report['preserved']=len(records)-len(accepted)
    return out,details,report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('xlsx',type=Path);p.add_argument('--rules',type=Path,required=True);p.add_argument('--designer-root',type=Path,required=True);p.add_argument('--hidden-ids',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    root=a.designer_root.resolve();dest=a.output.resolve()
    if dest.exists() or dest==root or root in dest.parents or dest==ROOT or ROOT in dest.parents: p.error('new external output required')
    hidden=load(a.hidden_ids);assert isinstance(hidden,list) and all(type(i) is int for i in hidden) and len(hidden)==len(set(hidden))
    _,_,rows=INTAKE['xlsx_rows'](a.xlsx);rules=INTAKE['private_rules'](a.rules);index=load(root/'data/catalog-index.json');shards={x.relative_to(root/'data').as_posix():load(x) for x in (root/'data/details').glob('*.json')}
    from archive_guard import apply_archive_guards
    rules,archive_matches=apply_archive_guards(rules,rows,designer_root=root)
    out,docs,report=prepare(index,shards,rows,rules,set(map(str,hidden)))
    report['archiveGuard']=archive_matches['designer']
    assert prepare(out,docs,rows,rules,set(map(str,hidden)))[:2]==(out,docs),'Repeated designer import changed values'
    dest.mkdir(mode=0o700,parents=True)
    for k,v in {'data/catalog-index.json':out,**{'data/'+k:v for k,v in docs.items()},'private-designer-review.json':report}.items():
        q=dest/k;q.parent.mkdir(parents=True,exist_ok=True);q.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in report.items()}))
if __name__=='__main__':main()
