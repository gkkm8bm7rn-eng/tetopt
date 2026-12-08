'use strict';
/* Maintenance v2: active immutable snapshots only; no automatic publication. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function fail(ok,msg){if(!ok)throw Error(msg)}
function epoch(s){fail(typeof s==='string'&&/^[A-Za-z0-9][A-Za-z0-9._-]{0,150}$/.test(s)&&!s.includes('..'),'Invalid release ID');return s}
function rel(s){fail(typeof s==='string'&&/^[A-Za-z0-9_./-]+$/.test(s)&&!s.startsWith('/')&&s.split('/').every(x=>x&&x!=='.'&&x!=='..'),'Unsafe path '+s);return s}
const get=(root,p)=>fs.readFileSync(path.join(root,rel(p)));
const json=b=>JSON.parse(b.toString('utf8'));
const bytes=x=>Buffer.from(JSON.stringify(x)+'\n');
function workerParts(s){
  const sh=s.match(/const SHELL_VERSION="([^"]+)";/),r=s.match(/const RESOURCES=(\[[\s\S]*?\]);/);
  fail(sh&&r&&s.includes("const DATA_PATH=new URL('data/releases/'")&&s.includes('Release checksum mismatch'),'Old or invalid worker');
  const resources=JSON.parse(r[1]);fail(Array.isArray(resources)&&resources.length&&new Set(resources.map(x=>x.url)).size===resources.length,'Bad resource manifest');
  for(const x of resources){rel(x.url.split('?')[0]);fail(/^[a-f0-9]{64}$/.test(x.sha256),'Bad checksum')}
  return {shell:sh[1],resources}
}
function indexShape(index,marker){
  fail(Array.isArray(index.products)&&index.stats&&marker.counts,'Invalid index');
  const models=new Set(),variants=new Map(),articles=new Map(),shards=new Set();
  for(const p of index.products){
    fail(typeof p.id==='string'&&!models.has(p.id)&&Array.isArray(p.variants)&&p.variants.length&&p.variantCount===p.variants.length,'Invalid model '+p.id);models.add(p.id);
    fail(/^details\/\d+\.json$/.test(p.detailShard),'Invalid detail path '+p.id);shards.add(p.detailShard);
    for(const v of p.variants){const sid=String(v.sourceId);fail(/^\d+$/.test(sid)&&!variants.has(sid),'Invalid/duplicate sourceId '+sid);fail(rel(v.primaryImage).startsWith('assets/'),'Invalid cover '+sid);variants.set(sid,{p,v});if(v.article){const a=String(v.article);articles.set(a,(articles.get(a)||0)+1)}}
  }
  fail(models.size===index.stats.models&&models.size===marker.counts.models&&variants.size===index.stats.variants&&variants.size===marker.counts.variants,'Catalog counts disagree');
  return {models,variants,articles,shards,missingArticles:[...variants.values()].filter(x=>!x.v.article).length}
}
function commonIndex(p){
  const keys=['sourceId','article','supplierName','specs','label','primaryImage','isNew','availability','axes'];
  return {id:p.id,name:p.name,category:p.category,collection:p.collection,variants:p.variants.map(v=>Object.fromEntries(keys.map(k=>[k,v[k]??null])))}
}
function compareIndexes(a,b){
  fail(eq(a.index.products.map(commonIndex),b.index.products.map(commonIndex)),'Shared product metadata/order differs');
  const retailDifferences=[];for(const [sid,x] of a.shape.variants){const y=b.shape.variants.get(sid);if(x.v.retailPrice!==y.v.retailPrice)retailDifferences.push({sourceId:sid,article:x.v.article??null,tetopt:x.v.retailPrice,forma:y.v.retailPrice})}
  return {models:a.shape.models.size,variants:a.shape.variants.size,missingArticles:a.shape.missingArticles,retailDifferences}
}
function shellPlan(s,newEpoch,newShell,hash,readNew){
  epoch(newEpoch);epoch(newShell);const old=s.marker.epoch,parsed=workerParts(s.worker);
  fail(newEpoch!==old&&newShell!==parsed.shell,'New ID required');
  const oldBase='./data/releases/'+old+'/',newBase='./data/releases/'+newEpoch+'/';
  fail(s.app.includes(oldBase)&&s.html.includes(parsed.shell),'Active runtime mismatch');
  const app=s.app.split(oldBase).join(newBase),html=s.html.split(parsed.shell).join(newShell);
  const resources=parsed.resources.map(r=>{const url=r.url.split(parsed.shell).join(newShell).split('data/releases/'+old+'/').join('data/releases/'+newEpoch+'/');const p=url.split('?')[0];return {...r,url,sha256:hash(p==='app.js'?app:p==='index.html'?html:readNew(p))}});
  const worker=s.worker.replace(/const SHELL_VERSION="[^"]+";/,'const SHELL_VERSION='+JSON.stringify(newShell)+';').replace(/const RESOURCES=\[[\s\S]*?\];/,'const RESOURCES='+JSON.stringify(resources,null,2)+';');
  fail(workerParts(worker).shell===newShell,'Worker generation failed');
  return {app,html,worker,resources}
}
function approvedPrice(site,fields,old){
  const keys=site==='tetopt'?['wholesalePrice','retailPrice']:['retailPrice','designerPrice','designerDiscountPercent'];
  fail(fields&&eq(Object.keys(fields).sort(),keys.slice().sort()),'Supply complete price tuple for '+site);
  for(const k of keys)fail(Number.isSafeInteger(fields[k])&&fields[k]>0,'Invalid '+k);
  if(site==='forma'){
    fail([10,15].includes(fields.designerDiscountPercent),'Designer discount requires 10 or 15');
    fail(fields.designerPrice*100===fields.retailPrice*(100-fields.designerDiscountPercent),'Designer price must be exact; nonstandard rounding requires manual review');
  }
  if(old)for(const k of keys)fail(Object.hasOwn(old,k),'Missing expected price '+k);
}
function changeExisting(snapshot,site,update){
  const sid=String(update.sourceId),hit=snapshot.shape.variants.get(sid);
  fail(hit&&update.article&&String(hit.v.article)===String(update.article),'Unknown/mismatched identity '+sid);
  const {p,v}=hit,d=snapshot.details.get(p.detailShard).products[p.id].variants.find(x=>String(x.sourceId)===sid);
  const fields=update.common||{},pricing=update.prices?.[site],expected=update.expected?.[site]||{};
  fail(Object.keys(fields).every(k=>['specs','label','isNew','availability'].includes(k)),'Unsupported common field; media and new products require reviewed intake');
  fail(!Object.hasOwn(fields,'specs')||Object.hasOwn(fields,'label'),'Explicit index/detail labels are required with new specs');
  for(const k of Object.keys(fields)){
    if(k==='label'){
      const l=fields.label,prior=expected.label;
      fail(l&&prior&&eq(Object.keys(l).sort(),['detail','index'])&&eq(Object.keys(prior).sort(),['detail','index']),'Specify both labels and their expected values');
      fail(eq(v.label??null,prior.index)&&eq(d.label??null,prior.detail),'Stale expected label '+sid);
      fail([l.index,l.detail].every(x=>x===null||typeof x==='string'),'Invalid label value');
      continue;
    }
    fail(Object.hasOwn(expected,k)&&eq(v[k]??null,expected[k])&&eq(d[k]??null,expected[k]),'Stale expected field '+sid+' '+k);
    fail(k==='isNew'?typeof fields[k]==='boolean':typeof fields[k]==='string','Invalid field type '+k);
  }
  if(pricing){approvedPrice(site,pricing,expected);for(const k of Object.keys(pricing))fail(eq(v[k],expected[k])&&eq(d[k],expected[k]),'Stale expected price '+sid+' '+k)}
  const other=Object.fromEntries(Object.entries(fields).filter(([k])=>k!=='label'));
  for(const q of [v,d]){Object.assign(q,other);if(pricing)Object.assign(q,pricing)}
  if(Object.hasOwn(fields,'label')){for(const [q,l] of [[v,fields.label.index],[d,fields.label.detail]]){if(l===null)delete q.label;else q.label=l}}
}
function readSnapshot(root,site,verifyBytes=false){
  root=fs.realpathSync(root);
  const marker=json(get(root,'data/current-public-release.json')),base='data/releases/'+epoch(marker.epoch)+'/';
  const index=json(get(root,base+'catalog-index.json')),shape=indexShape(index,marker);
  const app=get(root,'app.js').toString('utf8'),html=get(root,'index.html').toString('utf8'),worker=get(root,'sw.js').toString('utf8');
  const manifest=workerParts(worker);fail(app.includes('./'+base)&&html.includes(manifest.shell),'Marker/runtime mismatch');
  const urls=new Set();
  for(const r of manifest.resources){const p=r.url.split('?')[0];fail(!urls.has(p),'Duplicate resource '+p);urls.add(p);fail(hash(get(root,p))===r.sha256,'Manifest checksum mismatch '+p);if(p.startsWith('data/'))fail(p.startsWith(base),'Mixed catalog versions')}
  const details=new Map(),gallery=new Map(),media=new Set(),seen=new Set();
  let labels=0;
  const cats=json(get(root,base+'category-assignments.json')),routing=json(get(root,base+'catalog-routing.json'));
  for(const p of [base+'catalog-index.json',base+'category-assignments.json',base+'catalog-routing.json',...Array.from(shape.shards,p=>base+p)])fail(urls.has(p),'Resource missing '+p);
  const actualShards=fs.readdirSync(path.join(root,base,'details')).filter(n=>n.endsWith('.json')).map(n=>'details/'+n).sort();
  fail(eq(actualShards,Array.from(shape.shards).sort()),'Unreferenced/missing detail files');
  for(const shard of shape.shards){
    const doc=json(get(root,base+shard));details.set(shard,doc);
    for(const [id,p] of Object.entries(doc.products)){
      fail(!seen.has(id)&&shape.models.has(id),'Unknown/duplicate detail '+id);seen.add(id);
      const ix=index.products.find(m=>m.id===id);
      fail(ix.detailShard===shard&&ix.detailMediaRevision===doc.mediaRevision&&p.detailMediaRevision===doc.mediaRevision,'Detail revision mismatch '+id);
      for(const k of ['id','name','category','collection','variantCount','detailShard'])fail(eq(ix[k],p[k]),'Detail model mismatch '+id+' '+k);
      fail(eq(ix.variants.map(v=>v.sourceId),p.variants.map(v=>v.sourceId)),'Detail order mismatch '+id);
      for(let i=0;i<ix.variants.length;i++){
        const a=ix.variants[i],b=p.variants[i],sid=String(a.sourceId);
        for(const k of Object.keys(a)){if(k==='label'){if(!eq(a[k],b[k]))labels++;continue}fail(eq(a[k],b[k]),'Index/detail mismatch '+sid+' '+k)}
        if(site==='forma')fail(!Object.hasOwn(a,'wholesalePrice')&&!Object.hasOwn(b,'wholesalePrice'),'Wholesale price in FORMA');
        if(site==='tetopt')fail(!Object.hasOwn(a,'designerPrice')&&!Object.hasOwn(b,'designerPrice'),'Designer price in TETOpt');
        const pics=b.images||[b.primaryImage];fail(Array.isArray(pics)&&pics.length&&pics[0]===a.primaryImage&&new Set(pics).size===pics.length,'Gallery order/duplicate '+sid);
        for(const f of pics){fail(rel(f).startsWith('assets/'),'Invalid image '+f);fail(fs.statSync(path.join(root,f)).isFile(),'Missing media '+f);media.add(f)}
        fail(Object.hasOwn(cats.assignments,sid),'Category assignment missing '+sid);gallery.set(sid,pics);
      }
    }
  }
  fail(seen.size===shape.models.size&&gallery.size===shape.variants.size&&media.size===marker.counts.visibleMedia,'Detail/media counts mismatch');
  const mediaHashes=verifyBytes?new Map([...media].map(f=>[f,hash(get(root,f))])):null;
  return {root,site,marker,base,index,shape,app,html,worker,details,cats,routing,gallery,media,mediaHashes,labelDifferences:labels}
}
function compare(a,b){
  const result=compareIndexes(a,b);
  fail(eq(a.cats,b.cats)&&eq(a.routing,b.routing),'Common category/routing mismatch');
  for(const [sid,pics] of a.gallery)fail(eq(pics,b.gallery.get(sid)),'Different gallery '+sid);
  fail(a.media.size===b.media.size,'Different media counts');
  if(a.mediaHashes&&b.mediaHashes)for(const [p,h] of a.mediaHashes)fail(h===b.mediaHashes.get(p),'Different media bytes '+p);
  return {...result,photos:a.media.size,detailFiles:[a.details.size,b.details.size],mediaBytesCompared:!!a.mediaHashes}
}
function publicReport(s){return {site:s.site,epoch:s.marker.epoch,models:s.shape.models.size,variants:s.shape.variants.size,photos:s.media.size,details:s.details.size,missingArticles:s.shape.missingArticles,duplicateArticleValues:[...s.shape.articles].filter(x=>x[1]>1).length,labelDifferences:s.labelDifferences}}
function put(root,p,body){const f=path.join(root,rel(p));fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,body,{flag:'wx'})}
function outside(output,roots){const parent=fs.realpathSync(path.dirname(output));const resolved=path.join(parent,path.basename(output));for(const root of roots)fail(resolved!==root&&!resolved.startsWith(root+path.sep),'Output must be outside source checkout');fail(!fs.existsSync(resolved),'Output already exists');return resolved}
function candidate(s,out,id,commonId){
  const ep=epoch(commonId+'-'+s.site),shell=epoch(id+'-'+s.site);
  fail(!fs.existsSync(path.join(s.root,'data/releases',ep)),'Release ID already used');
  const old=s.base,newBase='data/releases/'+ep+'/',documents=new Map();
  const unchangedOrNew=(name,doc)=>{const original=get(s.root,old+name);return eq(json(original),doc)?original:bytes(doc)};
  documents.set(newBase+'catalog-index.json',unchangedOrNew('catalog-index.json',s.index));
  documents.set(newBase+'category-assignments.json',get(s.root,old+'category-assignments.json'));
  documents.set(newBase+'catalog-routing.json',get(s.root,old+'catalog-routing.json'));
  for(const [shard,doc] of s.details)documents.set(newBase+shard,unchangedOrNew(shard,doc));
  const plan=shellPlan(s,ep,shell,hash,p=>documents.has(p)?documents.get(p):get(s.root,p));
  for(const [p,b] of documents)put(out,p,b);
  put(out,'app.js',plan.app);put(out,'index.html',plan.html);put(out,'sw.js',plan.worker);
  put(out,'data/current-public-release.json',bytes({...s.marker,epoch:ep,commonEpoch:commonId,maintenanceVersion:2}));
  for(const r of plan.resources){const p=r.url.split('?')[0],f=path.join(out,p);fail(hash(fs.existsSync(f)?fs.readFileSync(f):get(s.root,p))===r.sha256,'Candidate resource checksum failed '+p)}
  return {site:s.site,previousEpoch:s.marker.epoch,epoch:ep,shell,resources:plan.resources.length}
}
function run(){
  const [cmd,...args]=process.argv.slice(2);
  if(cmd==='audit'){fail(args.length===2||args.length===3&&args[2]==='--media-bytes','audit ROOT tetopt|forma [--media-bytes]');fail(['tetopt','forma'].includes(args[1]),'Invalid site');console.log(JSON.stringify(publicReport(readSnapshot(args[0],args[1],args[2]==='--media-bytes')),null,2));return}
  if(cmd==='compare'){fail(args.length===2||args.length===3&&args[2]==='--media-bytes','compare TETOPT_ROOT FORMA_ROOT [--media-bytes]');const exact=args[2]==='--media-bytes';const a=readSnapshot(args[0],'tetopt',exact),b=readSnapshot(args[1],'forma',exact);const report=compare(a,b);console.log(JSON.stringify({...report,retailDifferences:report.retailDifferences.length},null,2));return}
  if(cmd==='prepare'){
    fail(args.length===5,'prepare TETOPT_ROOT FORMA_ROOT APPROVED_BATCH_JSON RELEASE_ID OUTPUT_DIRECTORY');
    const a=readSnapshot(args[0],'tetopt',true),b=readSnapshot(args[1],'forma',true),before=compare(a,b);
    const batch=json(fs.readFileSync(args[2])),id=epoch(args[3]),output=outside(path.resolve(args[4]),[a.root,b.root]);
    fail(batch.schemaVersion===1&&typeof batch.source==='string'&&batch.source.trim()&&eq(batch.expectedEpochs,{tetopt:a.marker.epoch,forma:b.marker.epoch})&&Array.isArray(batch.updates),'Batch is not bound to current pair');
    fail(Object.keys(batch).every(k=>['schemaVersion','source','expectedEpochs','updates'].includes(k)),'Unsupported batch fields');
    const seen=new Set();for(const u of batch.updates){
      fail(u&&Object.keys(u).every(k=>['sourceId','article','expected','common','prices'].includes(k)),'Unsupported update fields');
      const sid=String(u.sourceId);fail(!seen.has(sid),'Duplicate update '+sid);seen.add(sid);
      fail(u.expected&&Object.keys(u.expected).every(k=>['tetopt','forma'].includes(k))&&(!u.prices||Object.keys(u.prices).every(k=>['tetopt','forma'].includes(k))),'Invalid update site');
      fail(Object.keys(u.common||{}).length+Object.keys(u.prices||{}).length>0,'Empty update '+sid);
      changeExisting(a,'tetopt',u);changeExisting(b,'forma',u)
    }
    const after=compare(a,b),tmp=fs.mkdtempSync(path.join(path.dirname(output),'.release-candidate-'));
    try{const sites=[candidate(a,path.join(tmp,'tetopt'),id,id),candidate(b,path.join(tmp,'forma'),id,id)];
      put(tmp,'report.json',bytes({maintenanceVersion:2,source:batch.source,updates:[...seen],before:{models:before.models,variants:before.variants,photos:before.photos},after:{models:after.models,variants:after.variants,photos:after.photos},sites,publication:'NOT PUBLISHED; overlays require browser checks and review'}));
      fs.renameSync(tmp,output);console.log(JSON.stringify({output,sites,updates:seen.size,publication:'not published'},null,2))
    }catch(e){fs.rmSync(tmp,{recursive:true,force:true});throw e}return
  }
  throw Error('Commands: audit ROOT SITE [--media-bytes] | compare TETOPT_ROOT FORMA_ROOT [--media-bytes] | prepare TETOPT_ROOT FORMA_ROOT BATCH_JSON RELEASE_ID OUTPUT_DIR');
}
if(require.main===module){try{run()}catch(e){console.error('RELEASE BLOCKED: '+e.message);process.exitCode=1}}
module.exports={workerParts,indexShape,compareIndexes,shellPlan,approvedPrice,changeExisting,readSnapshot,compare,candidate};
