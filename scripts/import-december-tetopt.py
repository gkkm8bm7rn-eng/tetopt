#!/usr/bin/env python3
"""Import only reviewed December records, preserving TETOpt prices and old assets.
Exact approved WebP files are copied from the designer release and hash checked.
"""
import collections,copy,hashlib,io,json,pathlib,re,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
ROOT=pathlib.Path(__file__).resolve().parents[1]
DATA=ROOT/'data'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def save(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
plan=load(ROOT/'scripts/december-tetopt-import-plan.json')
rows=plan['rows']
assert len(rows)==len({r['article'] for r in rows})==66
assert sum(bool(r['images']) for r in rows)==59
assert sum(len(r['images']) for r in rows)==227
assert {r['article'] for r in rows if not r['images']}=={'25761','25792','25799','25796','25765','25768','25763'}
for r in rows:
    assert r['article'].isdigit() and r['name'] and r['specs']
    assert isinstance(r['customerPrice'],int) and 0<r['customerPrice']<r['retailPrice'] and r['customerPrice']%10==0
    assert not set(r)&{'designerPrice','supplierWholesalePrice','wholesalePromoPrice','wholesalePrice'}
idx=load(DATA/'catalog-index.json');cats=load(DATA/'category-assignments.json')
labels=cats['categoryLabels'];assignment=cats['assignments']
shards={p.name:load(p) for p in (DATA/'details').glob('*.json')}
before_idx=copy.deepcopy(idx);before_shards=copy.deepcopy(shards);before_cats=copy.deepcopy(cats)
models={p['id']:p for p in idx['products']}
ivmap={int(v['sourceId']):(p,v) for p in idx['products'] for v in p['variants']}
dvmap={int(v['sourceId']):(p,v) for s in shards.values() for p in s['products'].values() for v in p['variants']}
assert len(models)==idx['stats']['models']==591
assert len(ivmap)==len(dvmap)==idx['stats']['variants']==1433
assert set(ivmap)==set(dvmap)
assert '016.json' not in shards
old_articles=collections.Counter(str(v['article']) for p,v in ivmap.values() if v.get('article'))
assert all(v==1 for v in old_articles.values())
assert set(old_articles)&{r['article'] for r in rows}=={'26227'}
aliases={574:1813,575:1814,576:1815,577:1816,618:1817,619:1818,620:1819,621:1820,1006:1873,1007:1874}
for old,new in aliases.items():
    op,ov=dvmap[old];np,nv=dvmap[new]
    assert not ov.get('article') and not nv.get('article')
    assert ov['specs'].strip()==nv['specs'].strip()
    assert op['id']==np['id'] or (str(ov.get('photoBankCode'))==str(nv.get('photoBankCode')) and ov.get('photoBankCode'))
# Fetch only exact public media URLs and refuse mismatched content.
def fetch(entry):
    rel=entry['path'];expected=entry['sha256']
    assert re.fullmatch(r'assets/products/[0-9]+/december-20261201-[0-9]{2}\.webp',rel)
    assert re.fullmatch(r'[0-9a-f]{64}',expected)
    target=ROOT/rel
    assert not target.exists(),rel
    url='https://gkkm8bm7rn-eng.github.io/forma-designer-private/'+rel+'?release='+plan['designerMediaCommit']
    for n in range(3):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'TETOpt-media-transfer/1.0'})
            with urllib.request.urlopen(req,timeout=35) as res:
                raw=res.read(16*1024*1024+1)
            assert len(raw)<=16*1024*1024 and hashlib.sha256(raw).hexdigest()==expected,(rel,'hash mismatch')
            with Image.open(io.BytesIO(raw)) as im:
                assert im.format=='WEBP' and min(im.size)>=250 and max(im.size)<=1500
                im.verify()
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            return rel
        except Exception as e:
            if n==2:raise
            time.sleep(2*(n+1))
entries=[x for r in rows for x in r['images']]
assert len({x['path'] for x in entries})==227
with ThreadPoolExecutor(max_workers=8) as pool:
    for i,rel in enumerate(pool.map(fetch,entries),1):
        if i%20==0 or i==227:print(f'Verified photo {i}/227',flush=True)
new_shard={'schemaVersion':next(iter(shards.values()))['schemaVersion'],'products':{}}
shards['016.json']=new_shard
updated=set();new=set();touched_models=set();touched_shards=set();results=[];pending=[]
for r in rows:
    a=r['article'];sid=int(r['sourceId']);mid=r['modelId'];codes=r['categoryCodes']
    assert codes and len(codes)==len(set(codes)) and all(c in labels for c in codes)
    if not r['images']:
        pending.append({k:r[k] for k in ('article','name','specs','retailPrice','customerPrice','categoryCodes')})
        continue
    if r['existingRecord']:
        p,iv=ivmap[sid];dp,dv=dvmap[sid]
        assert p['id']==dp['id']==mid
        assert not iv.get('article') or str(iv['article'])==a
        assert str(dv.get('article'))==a or str(dv.get('photoBankCode'))==a or sid in {1843,1852,1853}
        updated.add(sid)
    else:
        assert sid not in ivmap and sid not in dvmap
        new.add(sid)
        if mid in models:
            p=models[mid];dp=shards[pathlib.Path(p['detailShard']).name]['products'][mid]
        else:
            assert mid.startswith('model-dec-')
            p={'id':mid,'name':r['name'],'category':labels[codes[0]],'collection':'','variantCount':0,'detailShard':'details/016.json','variants':[]}
            dp={'id':mid,'name':r['name'],'category':labels[codes[0]],'collection':'','variantCount':0,'variants':[]}
            idx['products'].append(p);models[mid]=p;new_shard['products'][mid]=dp
        iv={'sourceId':sid};dv={'sourceId':sid,'name':r['name'],'category':labels[codes[0]],'collection':p.get('collection','')}
        p['variants'].append(iv);dp['variants'].append(dv);ivmap[sid]=(p,iv);dvmap[sid]=(dp,dv)
    paths=[im['path'] for im in r['images']]
    assert all(path.startswith(f'assets/products/{sid}/') for path in paths)
    common={'article':a,'supplierName':r['name'],'specs':r['specs'],'retailPrice':r['retailPrice'],'wholesalePrice':r['customerPrice'],'primaryImage':paths[0],'isNew':True,'availability':r['availability']}
    parts=[s.strip() for s in r['specs'].split(',') if s.strip()]
    label=' · '.join(parts[-2:]) if len(parts)>1 else parts[0]
    if a in {'25973','25981','26166','26167','25772'}:label=' · '.join(parts)
    iv.update(common);iv['label']=label
    dv.update(common);dv.update({'name':r['name'],'category':labels[codes[0]],'images':paths,'primaryImageVerified':True,'primaryImageSourceId':sid,'primaryImageManifest':'data/december-tetopt-release-report.json','primaryImageStatus':'verified-supplier-photobank-local','photoBankCode':int(a),'photoBankSource':f'https://price.tetchair.ru/download_photo/?id={a}','photoBankEnrichedAt':'2026-11-29','localImageCount':len(paths)})
    assert 'designerPrice' not in iv and 'designerPrice' not in dv
    if mid=='model-565':p['name']=r['name'];dp['name']=r['name']
    assignment[str(sid)]=codes
    p['variantCount']=len(p['variants']);dp['variantCount']=len(dp['variants'])
    touched_models.add(mid);touched_shards.add(pathlib.Path(p['detailShard']).name)
    results.append({'article':a,'name':r['name'],'modelId':mid,'sourceId':sid,'existingRecord':r['existingRecord'],'retailPrice':r['retailPrice'],'customerPrice':r['customerPrice'],'categoryCodes':codes,'images':paths,'imageSHA256':[im['sha256'] for im in r['images']]})
assert len(results)==59 and len(updated)==15 and len(new)==44
assert {1843,1852,1853}<=updated and set(aliases.values())<=updated
for old in before_idx['products']:
    p=models[old['id']]
    assert p['detailShard']==old['detailShard']
    for v in old['variants']:
        sid=int(v['sourceId'])
        if sid not in updated:assert ivmap[sid][1]==v,('old index changed',sid)
for s in before_shards.values():
    for old in s['products'].values():
        for v in old['variants']:
            sid=int(v['sourceId'])
            if sid not in updated:assert dvmap[sid][1]==v,('old detail changed',sid)
for sid,c in before_cats['assignments'].items():
    if int(sid) not in updated:assert assignment[sid]==c,('old category changed',sid)
for mid in touched_models:
    p=models[mid];dp=shards[pathlib.Path(p['detailShard']).name]['products'][mid]
    if 'categoryCodes' in p or 'categoryCodes' in dp:
        codes=list(dict.fromkeys(c for v in p['variants'] if int(v['sourceId']) not in aliases for c in assignment.get(str(v['sourceId']),[])))
        assert codes;p['categoryCodes']=codes;dp['categoryCodes']=codes
    assert p['variantCount']==dp['variantCount']==len(p['variants'])==len(dp['variants'])
    assert [v['sourceId'] for v in p['variants']]==[v['sourceId'] for v in dp['variants']]
idx['stats']['models']=len(models);idx['stats']['variants']=len(ivmap)
assert len(models)==623 and len(ivmap)==len(dvmap)==1477
assert set(ivmap)==set(dvmap)
articles=collections.Counter(str(v['article']) for p,v in ivmap.values() if v.get('article'))
assert all(n==1 for n in articles.values())
assert all(articles[r['article']]==(1 if r['images'] else 0) for r in rows)
for r in results:
    sid=r['sourceId'];p,iv=ivmap[sid];dp,dv=dvmap[sid]
    assert p['id']==dp['id']==r['modelId']
    for k in ('article','supplierName','specs','retailPrice','wholesalePrice','primaryImage','isNew','availability'):assert iv[k]==dv[k],(sid,k)
    assert iv['wholesalePrice']==r['customerPrice']<iv['retailPrice']
    assert assignment[str(sid)]==r['categoryCodes']
    assert dv['images']==r['images'] and dv['images'][0]==iv['primaryImage']
    for path,sha in zip(r['images'],r['imageSHA256']):assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha
save(DATA/'catalog-index.json',idx);save(DATA/'category-assignments.json',cats)
for shard in touched_shards:save(DATA/'details'/shard,shards[shard])
app=ROOT/'app.js';js=app.read_text(encoding='utf-8')
def replace(old,new):
    global js
    assert js.count(old)==1,old
    js=js.replace(old,new)
alias_js=json.dumps([[k,v] for k,v in aliases.items()],separators=(',',':'))
replace('const UNPUBLISHED_SOURCE_IDS=new Set([1843,1852,1853]);','const DECEMBER_VARIANT_ALIASES=new Map('+alias_js+');\nconst UNPUBLISHED_SOURCE_IDS=new Set(DECEMBER_VARIANT_ALIASES.keys());\nfunction migrateDecemberCartAliases(){let changed=false;for(const [oldId,newId] of DECEMBER_VARIANT_ALIASES){const old=String(oldId),next=String(newId);if(state.cart[old]){state.cart[next]=(Number(state.cart[next])||0)+Number(state.cart[old]);delete state.cart[old];changed=true}}if(changed)storage.write("forma:cart",state.cart)}')
replace('some(v=>(Number(v.sourceId)>=1724','some(v=>v.isNew===true||(Number(v.sourceId)>=1724')
replace("restoreSharedState();if(state.cart['1961'])","restoreSharedState();migrateDecemberCartAliases();if(state.cart['1961'])")
replace("async function openProduct(id,sourceId,{historyMode='push'}={}){const s=","async function openProduct(id,sourceId,{historyMode='push'}={}){const alias=DECEMBER_VARIANT_ALIASES.get(Number(sourceId));if(alias){const target=state.products.find(p=>p.variants.some(v=>Number(v.sourceId)===alias));if(target){id=target.id;sourceId=alias}}const s=")
app.write_text(js,encoding='utf-8')
report={'sourceSha256':plan['sourceSha256'],'baseCommit':plan['baseCommit'],'designerMediaCommit':plan['designerMediaCommit'],'pricingRule':plan['pricingRule'],'confirmed':66,'ready':59,'missing':7,'updatedExistingRecords':len(updated),'newVariants':len(new),'newModels':len(models)-len(before_idx['products']),'selectedPhotos':227,'rawModels':len(models),'rawVariants':len(ivmap),'visibleVariants':len(ivmap)-len(aliases),'supersededLegacyAliases':aliases,'results':results,'pending':pending}
save(DATA/'december-tetopt-release-report.json',report)
print(json.dumps({k:v for k,v in report.items() if k not in ('results','pending','supersededLegacyAliases')},ensure_ascii=False,indent=2))
