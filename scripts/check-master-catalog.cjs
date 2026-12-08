'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),cp=require('node:child_process'),assert=require('node:assert/strict');
const api=require('./master-catalog.cjs'),v2=require('./release-maintenance-v2.cjs');
const root=fs.mkdtempSync(path.join(os.tmpdir(),'master-regression-'));
function pixel(color){const zlib=require('node:zlib');function chunk(type,data){const b=Buffer.concat([Buffer.from(type),data]);let crc=0xffffffff;for(const byte of b){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}const head=Buffer.alloc(4),tail=Buffer.alloc(4);head.writeUInt32BE(data.length);tail.writeUInt32BE((crc^0xffffffff)>>>0);return Buffer.concat([head,b,tail])}const ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(1,0);ihdr.writeUInt32BE(1,4);ihdr[8]=8;ihdr[9]=6;return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),chunk('IHDR',ihdr),chunk('IDAT',zlib.deflateSync(Buffer.from([0,...color]))),chunk('IEND',Buffer.alloc(0))])}
const png=pixel([255,0,0,255]);
const write=(r,p,b)=>{const f=path.join(r,p);fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,b)};
const load=(r,p)=>JSON.parse(fs.readFileSync(path.join(r,p)));
function fixture(site){const r=path.join(root,site),ep='baseline-'+site,base='data/releases/'+ep+'/',pic='assets/products/1/01.png';
 const price=site==='tetopt'?{wholesalePrice:100,retailPrice:200}:{retailPrice:220,designerPrice:180,designerDiscountPercent:18};
 const v={sourceId:1,article:'A1',supplierName:'Chair',specs:'original',primaryImage:pic,label:'Index label',mediaRevision:'v1',...price};
 const p={id:'model-1',name:'Chair',category:'Chairs',collection:'',variantCount:1,detailShard:'details/001.json',detailMediaRevision:'r1',variants:[v]};
 const detail=structuredClone(p);detail.variants[0].images=[pic];detail.variants[0].label='Detail label';
 const docs={'catalog-index.json':{schemaVersion:2,stats:{models:1,variants:1,pageSize:24,dualAxisVariants:0},products:[p]},'details/001.json':{schemaVersion:2,products:{'model-1':detail},mediaRevision:'r1'},'category-assignments.json':{schemaVersion:1,categoryLabels:{'3':'Chairs'},assignments:{'1':['3']}},'catalog-routing.json':{schemaVersion:1,aliases:{'9':1},movedLinks:{}}};
 for(const [p,d] of Object.entries(docs))write(r,base+p,JSON.stringify(d,null,2)+'\n');write(r,pic,png);write(r,'app.js',"const DATA_BASE='./"+base+"';");write(r,'index.html','<script src="app.js?v=shell-'+site+'"></script>');
 const resources=['app.js','index.html',...Object.keys(docs).map(p=>base+p)].map(url=>({url,sha256:api.hash(fs.readFileSync(path.join(r,url)))}));
 write(r,'sw.js','const SHELL_VERSION="shell-'+site+'";\nconst RESOURCES='+JSON.stringify(resources)+';\nconst DATA_PATH=new URL(\'data/releases/\',\'https://example.test/\');\n// Release checksum mismatch');
 write(r,'data/current-public-release.json',JSON.stringify({epoch:ep,counts:{models:1,variants:1,visibleMedia:1}}));
 cp.execFileSync('git',['init','-q',r]);cp.execFileSync('git',['-C',r,'add','.']);cp.execFileSync('git',['-C',r,'-c','user.name=Regression','-c','user.email=regression@example.invalid','commit','-qm','fixture']);return r;
}
function overlay(source,patch,dest){fs.cpSync(source,dest,{recursive:true});fs.cpSync(patch,dest,{recursive:true,force:true})}
function snapshot(root){const s=v2.readSnapshot(root,path.basename(root).startsWith('f')?'forma':'tetopt',true);return {index:structuredClone(s.index),details:structuredClone([...s.details]),media:[...s.mediaHashes]}}
try{
 const t=fixture('tetopt'),f=fixture('forma'),master=path.join(root,'master'),out=path.join(root,'no-op');const before=[snapshot(t),snapshot(f)];
 api.bootstrap(t,f,master);assert.equal(api.load(master).history[0].retailDifferences,1);api.build(master,t,f,'noop',out);
 for(const [site,src] of [['tetopt',t],['forma',f]]){const dest=path.join(root,site+'-noop');overlay(src,path.join(out,site),dest);const a=v2.readSnapshot(src,site,true),b=v2.readSnapshot(dest,site,true);assert.deepEqual(a.index,b.index);for(const [p] of a.details)assert.deepEqual(fs.readFileSync(path.join(src,a.base,p)),fs.readFileSync(path.join(dest,b.base,p)));}
 console.log('PASS real snapshot format, separate historical prices, differing index/detail labels, byte-identical no-op data');
 const batchDir=path.join(root,'inbox');fs.mkdirSync(batchDir);write(batchDir,'one.png',png);const second=pixel([0,255,0,255]);write(batchDir,'two.png',second);
 const photo={file:'one.png',sha256:api.hash(png)},prices={tetopt:{wholesalePrice:150,retailPrice:300},forma:{retailPrice:300,designerPrice:255,designerDiscountPercent:15}};
 const base={schemaVersion:1,source:'approved fixture',batchId:'add-1',reviewed:true,expectedMasterHash:api.hash(fs.readFileSync(path.join(master,'master.json')))};
 const add={modelId:'model-new',model:{name:'New chair',category:'Chairs',collection:''},variant:{sourceId:2,article:'A2',supplierName:'New chair',specs:'new',label:'new'},prices,categories:['3'],photos:[photo]};
 const batch={...base,additions:[add,{...structuredClone(add),modelId:'model-1',model:undefined,variant:{...add.variant,sourceId:3,article:'A3'}}],photos:[{sourceId:1,article:'A1',expectedImages:['assets/products/1/01.png'],files:[{file:'two.png',sha256:api.hash(second)}]}]};
 write(batchDir,'batch.json',JSON.stringify(batch));const updated=path.join(root,'updated');api.intake(master,path.join(batchDir,'batch.json'),updated);const built=path.join(root,'built');api.build(updated,t,f,'added',built);
 const dests=[];for(const [site,src] of [['tetopt',t],['forma',f]]){const dest=path.join(root,site+'-built');overlay(src,path.join(built,site),dest);const s=v2.readSnapshot(dest,site,true);assert.equal(s.shape.models.size,2);assert.equal(s.shape.variants.size,3);assert.equal(s.details.size,2);assert.equal(s.gallery.get('1')[0],'assets/products/1/01.png');assert.equal(s.gallery.get('1').length,2);dests.push(s)}v2.compare(...dests);
 assert.deepEqual(before,[snapshot(t),snapshot(f)]);console.log('PASS new model, execution on existing model, append photos, new shard in worker, preserved inputs and old gallery');
 function rejects(change,pattern){const x=structuredClone(batch);change(x);write(batchDir,'bad.json',JSON.stringify(x));const bad=path.join(root,'rejected');assert.throws(()=>api.intake(master,path.join(batchDir,'bad.json'),bad),pattern);assert.equal(fs.existsSync(bad),false)}
 rejects(b=>b.expectedMasterHash='0'.repeat(64),/stale/);rejects(b=>b.additions[0].variant.sourceId=1,/sourceId/);rejects(b=>b.additions[0].variant.sourceId=9,/sourceId/);rejects(b=>b.additions[0].variant.article='A1',/article/);rejects(b=>b.additions[0].photos[0].sha256='0'.repeat(64),/checksum/);rejects(b=>b.additions[0].photos[0].file='../one.png',/Unsafe/);rejects(b=>b.additions[0].prices.forma.designerPrice=256,/exact/);rejects(b=>b.photos[0].expectedImages=[],/Stale/);rejects(b=>b.additions[0].variant.cost=7,/Unsupported/);
 const replay={...base,expectedMasterHash:api.hash(fs.readFileSync(path.join(updated,'master.json'))),additions:[add]};write(batchDir,'replay.json',JSON.stringify(replay));assert.throws(()=>api.intake(updated,path.join(batchDir,'replay.json'),path.join(root,'replay')),/already imported/);
 rejects(b=>b.photos[0].files=[photo],/already in gallery/);
 const inbox=path.join(root,'draft-inbox');write(inbox,'products.json',JSON.stringify([{...add,photos:undefined}]));write(inbox,'photos/2/01.png',png);cp.execFileSync(process.execPath,[path.join(__dirname,'prepare-catalog-intake.cjs'),master,inbox,'draft-1','confirmed fixture',path.join(inbox,'batch.json')]);const draft=load(inbox,'batch.json');assert.equal(draft.reviewed,false);assert.equal(draft.additions[0].photos[0].sha256,api.hash(png));assert.throws(()=>api.intake(master,path.join(inbox,'batch.json'),path.join(root,'unreviewed')),/Unreviewed/);
 console.log('PASS reject stale base, historical ID, duplicate SKU, wrong hash, traversal, unexpected supplier cost, invalid price, stale gallery and replay');
 const upd={...base,batchId:'prices',updates:[{sourceId:1,article:'A1',expected:{tetopt:{wholesalePrice:100,retailPrice:200},forma:{}},prices:{tetopt:{wholesalePrice:115,retailPrice:200}}}]};write(batchDir,'price.json',JSON.stringify(upd));const pm=path.join(root,'price-master');api.intake(master,path.join(batchDir,'price.json'),pm);assert.equal(api.load(pm).pricing.tetopt['1'].wholesalePrice,115);assert.equal(api.load(pm).pricing.forma['1'].designerPrice,180);
 const stale=path.join(root,'stale');fs.cpSync(t,stale,{recursive:true});write(stale,'data/current-public-release.json',JSON.stringify({epoch:'old'}));assert.throws(()=>api.build(master,stale,f,'stale-build',path.join(root,'stale-build')));
 console.log('PASS explicit price update without second markup; preserve other storefront; reject changed source snapshot');
}finally{fs.rmSync(root,{recursive:true,force:true})}
