'use strict';
// Private, local master. This program never pushes, deploys or changes its inputs.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),cp=require('node:child_process');
const v2=require('./release-maintenance-v2.cjs');
const sites=['tetopt','forma'],priceKeys=['wholesalePrice','retailPrice','designerPrice','designerDiscountPercent'];
const hash=b=>crypto.createHash('sha256').update(b).digest('hex'),bytes=x=>Buffer.from(JSON.stringify(x)+'\n');
const clone=x=>JSON.parse(JSON.stringify(x));
function canonical(x){if(Array.isArray(x))return x.map(canonical);if(x&&typeof x==='object')return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])]));return x}
const equal=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
function check(ok,msg){if(!ok)throw Error(msg)}
function safe(p){check(typeof p==='string'&&/^[A-Za-z0-9_./-]+$/.test(p)&&p.split('/').every(x=>x&&x!=='.'&&x!=='..'),'Unsafe path');return p}
function read(root,p){const base=fs.realpathSync(root),file=fs.realpathSync(path.join(base,safe(p)));check(file.startsWith(base+path.sep),'Path escapes input directory');return fs.readFileSync(file)}
function put(root,p,b){const f=path.join(root,safe(p));fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,b,{flag:'wx'})}
function strip(x){if(Array.isArray(x))return x.map(strip);if(x&&typeof x==='object')return Object.fromEntries(Object.entries(x).filter(([k])=>!priceKeys.includes(k)&&k!=='detailMediaRevision'&&k!=='mediaRevision').map(([k,v])=>[k,strip(v)]));return x}
function ordered(doc,template){if(Array.isArray(doc))return doc.map((x,i)=>ordered(x,template?.[i]));if(doc&&typeof doc==='object'){const keys=[...Object.keys(template||{}).filter(k=>Object.hasOwn(doc,k)),...Object.keys(doc).filter(k=>!Object.hasOwn(template||{},k))];return Object.fromEntries(keys.map(k=>[k,ordered(doc[k],template?.[k])]))}return doc}
function commit(root){return cp.execFileSync('git',['-C',root,'rev-parse','HEAD'],{encoding:'utf8'}).trim()}
function fingerprint(s){return hash(bytes({marker:s.marker,resources:v2.workerParts(s.worker).resources,media:[...s.mediaHashes].sort()}))}
function common(s){return {index:strip(s.index),details:Object.fromEntries([...s.details].map(([p,d])=>[p,strip(d)])),categories:s.cats,routing:s.routing}}
function atomic(output,inputs,fn){output=path.resolve(output);const parent=fs.realpathSync(path.dirname(output));output=path.join(parent,path.basename(output));for(const r of inputs){const base=fs.realpathSync(r);check(output!==base&&!output.startsWith(base+path.sep),'Output must be outside inputs')}check(!fs.existsSync(output),'Output already exists');const tmp=fs.mkdtempSync(path.join(parent,'.master-candidate-'));try{fn(tmp);fs.renameSync(tmp,output)}catch(e){fs.rmSync(tmp,{recursive:true,force:true});throw e}return output}
function writeMaster(root,m,mediaSource){
  for(const [p,entry] of Object.entries(m.media)){const b=read(mediaSource,p);check(hash(b)===entry.sha256&&b.length===entry.bytes,'Media checksum mismatch '+p);put(root,p,b)}
  const b=bytes(m);put(root,'master.json',b);put(root,'master.sha256',hash(b)+'\n');
}
function load(root){const b=read(root,'master.json');check(hash(b)===read(root,'master.sha256').toString().trim(),'Master checksum mismatch');const m=JSON.parse(b);check(m.schemaVersion===1&&m.catalog&&m.pricing&&m.media&&m.base,'Invalid master');return m}
function bootstrap(t,f,out){
  const pair=[v2.readSnapshot(t,'tetopt',true),v2.readSnapshot(f,'forma',true)];const report=v2.compare(...pair);
  check(equal(common(pair[0]),common(pair[1])),'Unreviewed common metadata difference');
  const m={schemaVersion:1,base:{},catalog:common(pair[0]),pricing:{},revisions:{},media:{},history:[],touchedShards:[]};
  const policies=pair.map(s=>{const match=s.html.match(/<script[^>]+id="catalogPolicy"[^>]*>([\s\S]*?)<\/script>/);check(match||!s.app.includes('const catalogPolicy='),'Missing active catalog policy');return match?JSON.parse(match[1]):{}});
  // Keep the existing per-site policies in their runtime. Intake rejects the union
  // of retired identities so a new record cannot silently disappear on either site.
  m.policies=Object.fromEntries(sites.map((site,i)=>[site,policies[i]]));
  m.policy={removedSourceIds:[...new Set(policies.flatMap(p=>p.removedSourceIds||[]))],excludedArticles:[...new Set(policies.flatMap(p=>p.excludedArticles||[]))],removedModels:[...new Set(policies.flatMap(p=>p.removedModels||[]))]};
  for(const s of pair){m.base[s.site]={commit:commit(s.root),epoch:s.marker.epoch,fingerprint:fingerprint(s)};m.pricing[s.site]={};m.revisions[s.site]={};
    for(const [sid,{v}] of s.shape.variants)m.pricing[s.site][sid]=Object.fromEntries(priceKeys.filter(k=>Object.hasOwn(v,k)).map(k=>[k,v[k]]));
    for(const [p,d] of s.details)m.revisions[s.site][p]=d.mediaRevision;
  }
  // Variant media revisions can differ from detail revisions; preserve every original value.
  m.variantRevisions={};for(const [sid,{v}] of pair[0].shape.variants)m.variantRevisions[sid]=v.mediaRevision;
  for(const [p,h] of pair[0].mediaHashes)m.media[p]={sha256:h,bytes:read(t,p).length};
  m.history.push({action:'bootstrap',base:m.base,counts:{models:report.models,variants:report.variants,photos:report.photos},retailDifferences:report.retailDifferences.length,missingArticles:report.missingArticles});
  atomic(out,[t,f],tmp=>writeMaster(tmp,m,t));return m.history[0];
}
function hydrate(m,s){
  check(commit(s.root)===m.base[s.site].commit&&fingerprint(s)===m.base[s.site].fingerprint,'Stale base '+s.site+'; reconcile from current pair before building');
  const index=clone(m.catalog.index),details=new Map();
  for(const p of index.products){p.detailMediaRevision=m.revisions[s.site][p.detailShard];for(const v of p.variants){const prices=m.pricing[s.site][String(v.sourceId)];keys(prices,s.site==='tetopt'?['retailPrice','wholesalePrice']:['retailPrice','designerPrice','designerDiscountPercent']);if(m.variantRevisions[String(v.sourceId)]!==undefined)v.mediaRevision=m.variantRevisions[String(v.sourceId)];Object.assign(v,prices)}}
  for(const [p,doc] of Object.entries(m.catalog.details)){const d=clone(doc);d.mediaRevision=m.revisions[s.site][p];for(const model of Object.values(d.products)){model.detailMediaRevision=d.mediaRevision;for(const v of model.variants){if(m.variantRevisions[String(v.sourceId)]!==undefined)v.mediaRevision=m.variantRevisions[String(v.sourceId)];Object.assign(v,m.pricing[s.site][String(v.sourceId)])}}details.set(p,ordered(d,s.details.get(p)))}
  s.index=ordered(index,s.index);s.details=details;s.cats=clone(m.catalog.categories);s.routing=clone(m.catalog.routing);
  s.shape=v2.indexShape(s.index,{counts:{models:s.index.stats.models,variants:s.index.stats.variants}});
  s.gallery=new Map();s.media=new Set();s.mediaHashes=new Map();for(const d of details.values())for(const p of Object.values(d.products))for(const v of p.variants){const pics=v.images||[v.primaryImage];s.gallery.set(String(v.sourceId),pics);for(const pic of pics){check(m.media[pic],'Unknown master photo '+pic);s.media.add(pic);s.mediaHashes.set(pic,m.media[pic].sha256)}}
  return s;
}
function build(master,t,f,id,out){
  check(/^[A-Za-z0-9][A-Za-z0-9._-]{0,100}$/.test(id)&&!id.includes('..'),'Invalid release ID');
  const m=load(master),pair=[v2.readSnapshot(t,'tetopt',true),v2.readSnapshot(f,'forma',true)].map(s=>hydrate(m,s));v2.compare(...pair);
  for(const [p,v] of Object.entries(m.media)){const b=read(master,p);check(hash(b)===v.sha256&&b.length===v.bytes,'Master photo changed '+p)}
  atomic(out,[master,t,f],tmp=>{
    for(const s of pair){
      const ep=id+'-'+s.site,base='data/releases/'+ep+'/',docs=new Map();
      const original=(name,doc)=>{const file=path.join(s.root,s.base+name);return fs.existsSync(file)&&equal(JSON.parse(fs.readFileSync(file)),doc)?fs.readFileSync(file):bytes(doc)};
      docs.set(base+'catalog-index.json',original('catalog-index.json',s.index));docs.set(base+'category-assignments.json',original('category-assignments.json',s.cats));docs.set(base+'catalog-routing.json',original('catalog-routing.json',s.routing));
      for(const [p,d] of s.details)docs.set(base+p,original(p,d));
      // Reuse the current runtime/cascade; never regenerate from obsolete templates.
      const plan=v2.shellPlan(s,ep,id+'-'+s.site,hash,p=>docs.has(p)?docs.get(p):read(s.root,p));
      const resources=plan.resources.filter(r=>!r.url.split('?')[0].startsWith('data/'));
      for(const [p,b] of docs)resources.push({url:p,sha256:hash(b)});
      const worker=plan.worker.replace(/const RESOURCES=\[[\s\S]*?\];/,'const RESOURCES='+JSON.stringify(resources,null,2)+';');
      const dest=path.join(tmp,s.site);for(const [p,b] of docs)put(dest,p,b);
      put(dest,'app.js',plan.app);put(dest,'index.html',plan.html);put(dest,'sw.js',worker);
      put(dest,'data/current-public-release.json',bytes({...s.marker,epoch:ep,commonEpoch:id,maintenanceVersion:3,counts:{...s.marker.counts,models:s.shape.models.size,variants:s.shape.variants.size,visibleMedia:s.media.size},masterRevision:hash(read(master,'master.json'))}));
      for(const p of s.media){const file=path.join(s.root,p),b=read(master,p);if(fs.existsSync(file))check(hash(fs.readFileSync(file))===hash(b),'Existing asset collision '+p);else put(dest,p,b)}
      for(const r of resources){const p=r.url.split('?')[0],file=path.join(dest,p);check(hash(fs.existsSync(file)?fs.readFileSync(file):read(s.root,p))===r.sha256,'Generated manifest mismatch '+p)}
    }
    put(tmp,'report.json',bytes({publication:'NOT PUBLISHED',masterRevision:hash(read(master,'master.json')),base:m.base,counts:{models:pair[0].shape.models.size,variants:pair[0].shape.variants.size,photos:pair[0].media.size},history:m.history}));
  });return {output:out,publication:'not published'};
}
function locate(m,sid){for(const p of m.catalog.index.products){const v=p.variants.find(v=>String(v.sourceId)===sid);if(v)return {p,v,d:m.catalog.details[p.detailShard].products[p.id].variants.find(v=>String(v.sourceId)===sid)}}}
function keys(obj,allowed){check(obj&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).every(k=>allowed.includes(k)),'Unsupported input fields')}
function photoBytes(b,ext){check(b.length>=32&&b.length<=30*1024*1024,'Invalid photo size');check(ext==='webp'?b.toString('ascii',0,4)==='RIFF'&&b.toString('ascii',8,12)==='WEBP'&&b.readUInt32LE(4)+8===b.length:ext==='png'?b.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex')):b[0]===255&&b[1]===216&&b[b.length-2]===255&&b[b.length-1]===217,'Invalid image container')}
function intake(master,batchFile,out){
  const m=load(master),b=JSON.parse(fs.readFileSync(batchFile)),batchRoot=path.dirname(fs.realpathSync(batchFile));
  keys(b,['schemaVersion','expectedMasterHash','source','batchId','reviewed','additions','photos','updates']);
  check(b.schemaVersion===1&&b.expectedMasterHash===hash(read(master,'master.json'))&&typeof b.source==='string'&&b.source.trim()&&typeof b.batchId==='string'&&/^[A-Za-z0-9_-]+$/.test(b.batchId)&&b.reviewed===true,'Unreviewed or stale intake');
  check(!m.history.some(h=>h.batchId===b.batchId),'Batch already imported');
  for(const k of ['additions','photos','updates'])check(b[k]===undefined||Array.isArray(b[k]),'Invalid operation list');
  check((b.additions?.length||0)+(b.photos?.length||0)+(b.updates?.length||0)>0,'Empty intake');
  const staged=new Map(),seen=new Set(),touched=new Set(m.touchedShards);
  function gallery(sid,items){check(Array.isArray(items)&&items.length,'Empty photos');const paths=[];
    for(const item of items){keys(item,['file','sha256']);check(/^[a-f0-9]{64}$/.test(item.sha256),'Missing approved photo checksum');const data=read(batchRoot,safe(item.file)),ext=path.extname(item.file).slice(1).toLowerCase();check(['webp','jpg','jpeg','png'].includes(ext),'Unsupported photo format');photoBytes(data,ext);check(hash(data)===item.sha256,'Photo checksum mismatch');const p='assets/products/'+sid+'/master-'+item.sha256+'.'+ext;check(!paths.includes(p),'Duplicate photo');paths.push(p);m.media[p]={sha256:item.sha256,bytes:data.length};staged.set(p,data)}return paths;
  }
  const articleExists=a=>m.catalog.index.products.some(p=>p.variants.some(v=>String(v.article)===String(a)));
  for(const item of b.additions||[]){
    keys(item,['modelId','model','variant','prices','categories','photos']);keys(item.variant,['sourceId','article','supplierName','specs','label','isNew','availability','axes']);
    const v=clone(item.variant),sid=String(v.sourceId);check(Number.isSafeInteger(v.sourceId)&&v.sourceId>0&&!locate(m,sid)&&!seen.has(sid)&&!Object.hasOwn(m.catalog.routing.aliases||{},sid)&&!(m.policy.removedSourceIds||[]).includes(v.sourceId),'Duplicate/invalid sourceId');seen.add(sid);
    check(typeof v.article==='string'&&v.article.trim()&&!articleExists(v.article)&&!(m.policy.excludedArticles||[]).includes(v.article),'Missing/duplicate article');
    check(!(m.policy.removedModels||[]).includes(item.modelId),'Retired model');
    check(typeof v.specs==='string'&&v.specs.trim()&&typeof v.supplierName==='string'&&v.supplierName.trim()&&typeof v.label==='string','Missing variant metadata');
    check(v.isNew===undefined||typeof v.isNew==='boolean','Invalid isNew');check(v.availability===undefined||typeof v.availability==='string','Invalid availability');
    if(v.axes){keys(v.axes,['soft','hard']);for(const axis of Object.values(v.axes)){keys(axis,['label','hex']);check(typeof axis.label==='string'&&/^#[a-fA-F0-9]{6}$/.test(axis.hex),'Invalid approved color')}}
    keys(item.prices,sites);for(const site of sites){v2.approvedPrice(site,item.prices[site]);m.pricing[site][sid]=clone(item.prices[site])}
    let p=m.catalog.index.products.find(p=>p.id===item.modelId);
    if(!p){keys(item.model,['name','category','collection']);check(typeof item.modelId==='string'&&/^[A-Za-z0-9_-]+$/.test(item.modelId)&&!Object.keys(m.catalog.routing.movedLinks||{}).some(k=>k.split('/')[0]===item.modelId)&&Object.values(item.model).every(x=>typeof x==='string')&&typeof item.model.collection==='string'&&item.model.name&&item.model.category,'Invalid new model');
      const num=Math.max(0,...Object.keys(m.catalog.details).map(p=>Number(p.match(/\d+/)[0])))+1,shard='details/'+String(num).padStart(3,'0')+'.json';
      p={id:item.modelId,...clone(item.model),variantCount:0,detailShard:shard,variants:[]};m.catalog.index.products.push(p);m.catalog.details[shard]={schemaVersion:2,products:{[p.id]:clone(p)}};
    }else check(item.model===undefined,'Existing model metadata requires separate reviewed update');
    check(Array.isArray(item.categories)&&item.categories.length&&new Set(item.categories).size===item.categories.length&&item.categories.every(c=>Object.hasOwn(m.catalog.categories.categoryLabels,c)),'Unknown categories');
    const pics=gallery(sid,item.photos);v.primaryImage=pics[0];v.isNew=v.isNew??true;m.variantRevisions[sid]=hash(bytes(pics)).slice(0,20);
    p.variants.push(v);p.variantCount=p.variants.length;const d=m.catalog.details[p.detailShard].products[p.id];d.variants.push({...clone(v),name:p.name,category:p.category,collection:p.collection,images:pics,galleryVisuallyReviewed:true});d.variantCount=p.variantCount;m.catalog.categories.assignments[sid]=clone(item.categories);touched.add(p.detailShard);
  }
  for(const item of b.photos||[]){
    keys(item,['sourceId','article','expectedImages','files']);const sid=String(item.sourceId),hit=locate(m,sid);check(hit&&typeof item.article==='string'&&item.article.trim()&&String(hit.v.article)===item.article,'Unknown photo identity');check(!seen.has(sid),'Duplicate operation');seen.add(sid);
    const old=hit.d.images||[hit.d.primaryImage];check(equal(old,item.expectedImages),'Stale gallery');const added=gallery(sid,item.files);check(added.every(p=>!old.includes(p)&&!old.some(q=>m.media[q].sha256===m.media[p].sha256)),'Photo already in gallery');hit.d.images=[...old,...added];m.variantRevisions[sid]=hash(bytes(hit.d.images)).slice(0,20);touched.add(hit.p.detailShard);
  }
  for(const u of b.updates||[]){
    keys(u,['sourceId','article','expected','common','prices']);const sid=String(u.sourceId),hit=locate(m,sid);check(hit&&typeof u.article==='string'&&u.article.trim()&&String(hit.v.article)===u.article&&!seen.has(sid),'Unknown/duplicate update');seen.add(sid);keys(u.common||{},['specs','label','isNew','availability']);keys(u.prices||{},sites);keys(u.expected,sites);
    check(Object.keys(u.common||{}).length+Object.keys(u.prices||{}).length>0,'Empty update');
    check(!Object.hasOwn(u.common||{},'specs')||Object.hasOwn(u.common,'label'),'Explicit labels required');
    for(const site of sites){const expected=u.expected[site];check(expected&&typeof expected==='object','Missing expected values');
      if(u.prices?.[site]){v2.approvedPrice(site,u.prices[site],expected);for(const k of Object.keys(u.prices[site]))check(equal(m.pricing[site][sid][k],expected[k]),'Stale price');m.pricing[site][sid]=clone(u.prices[site])}
      for(const [k,value] of Object.entries(u.common||{})){if(k==='label'){keys(value,['index','detail']);check(Object.hasOwn(value,'index')&&Object.hasOwn(value,'detail')&&Object.values(value).every(x=>x===null||typeof x==='string'),'Invalid labels');check(equal({index:hit.v.label??null,detail:hit.d.label??null},expected.label),'Stale labels')}else{check(Object.hasOwn(expected,k)&&equal(hit.v[k]??null,expected[k])&&equal(hit.d[k]??null,expected[k]),'Stale field');check(k==='isNew'?typeof value==='boolean':typeof value==='string','Invalid common value')}}
    }
    for(const [k,value] of Object.entries(u.common||{})){if(k==='label'){for(const [q,x] of [[hit.v,value.index],[hit.d,value.detail]]){if(x===null)delete q.label;else q.label=x}}else{hit.v[k]=value;hit.d[k]=value}}touched.add(hit.p.detailShard);
  }
  m.catalog.index.stats.models=m.catalog.index.products.length;m.catalog.index.stats.variants=m.catalog.index.products.reduce((n,p)=>n+p.variants.length,0);m.catalog.index.stats.dualAxisVariants=m.catalog.index.products.flatMap(p=>p.variants).filter(v=>v.axes?.soft&&v.axes?.hard).length;
  for(const p of touched){const rev=hash(bytes(m.catalog.details[p])).slice(0,20);for(const site of sites)m.revisions[site][p]=rev}
  m.touchedShards=[...touched];m.history.push({action:'intake',batchId:b.batchId,source:b.source,parent:hash(read(master,'master.json')),additions:b.additions?.length||0,photoUpdates:b.photos?.length||0,updates:b.updates?.length||0});
  atomic(out,[master,batchRoot],tmp=>{for(const [p,entry] of Object.entries(m.media)){const data=staged.has(p)?staged.get(p):read(master,p);check(hash(data)===entry.sha256,'Media checksum mismatch '+p);put(tmp,p,data)}const doc=bytes(m);put(tmp,'master.json',doc);put(tmp,'master.sha256',hash(doc)+'\n')});
  return m.history.at(-1);
}
function run(){const [cmd,...a]=process.argv.slice(2);let result;if(cmd==='bootstrap'&&a.length===3)result=bootstrap(...a);else if(cmd==='intake'&&a.length===3)result=intake(...a);else if(cmd==='build'&&a.length===5)result=build(...a);else throw Error('bootstrap TETOPT FORMA PRIVATE_MASTER | intake PRIVATE_MASTER APPROVED_BATCH_JSON NEW_PRIVATE_MASTER | build PRIVATE_MASTER TETOPT FORMA RELEASE_ID OUTPUT');console.log(JSON.stringify(result,null,2))}
if(require.main===module)try{run()}catch(e){console.error('MASTER BLOCKED: '+e.message);process.exitCode=1}
module.exports={bootstrap,intake,build,load,hydrate,strip,hash,bytes,equal,photoBytes};
