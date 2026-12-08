'use strict';
// Turn an inbox of product records and numbered photo folders into a reviewable batch.
const fs=require('node:fs'),path=require('node:path'),api=require('./master-catalog.cjs');
function run(){
 const [master,inbox,batchId,source,output]=process.argv.slice(2);if(!output)throw Error('PRIVATE_MASTER INBOX BATCH_ID SOURCE OUTPUT_JSON');
 const m=api.load(master),root=fs.realpathSync(inbox),records=JSON.parse(fs.readFileSync(path.join(root,'products.json')));
 if(!Array.isArray(records)||!source.trim()||!/^[A-Za-z0-9_-]+$/.test(batchId))throw Error('Invalid inbox metadata');
 const additions=[],photos=[],seen=new Set();
 const existing=new Map(m.catalog.index.products.flatMap(p=>p.variants.map(v=>[String(v.sourceId),{p,v,d:m.catalog.details[p.detailShard].products[p.id].variants.find(x=>x.sourceId===v.sourceId)}])));
 const photoRoot=path.join(root,'photos');
 for(const folder of fs.readdirSync(photoRoot).sort((a,b)=>a.localeCompare(b,'en',{numeric:true}))){
   if(!/^[1-9][0-9]*$/.test(folder))throw Error('Photo folders must use sourceId');
   const dir=path.join(photoRoot,folder);if(fs.lstatSync(dir).isSymbolicLink()||!fs.statSync(dir).isDirectory())throw Error('Expected a real photo folder');
   const files=fs.readdirSync(dir).sort((a,b)=>a.localeCompare(b,'en',{numeric:true})).map(name=>{if(!/^[A-Za-z0-9_.-]+\.(?:png|webp|jpe?g)$/i.test(name)||fs.lstatSync(path.join(dir,name)).isSymbolicLink())throw Error('Unsupported photo '+name);const b=fs.readFileSync(path.join(dir,name)),ext=path.extname(name).slice(1).toLowerCase();api.photoBytes(b,ext);return {file:'photos/'+folder+'/'+name,sha256:api.hash(b)}});
   if(!files.length)throw Error('Empty photo folder '+folder);seen.add(folder);
   const hit=existing.get(folder),rows=records.filter(r=>String(r.variant?.sourceId)===folder);
   if(hit){if(rows.length)throw Error('Use reviewed updates for existing product metadata');photos.push({sourceId:hit.v.sourceId,article:hit.v.article,expectedImages:hit.d.images||[hit.d.primaryImage],files})}
   else{if(rows.length!==1)throw Error('Exactly one product record required for '+folder);additions.push({...rows[0],photos:files})}
 }
 for(const r of records)if(!seen.has(String(r.variant?.sourceId)))throw Error('Product has no photos '+r.variant?.sourceId);
 if(fs.realpathSync(path.dirname(path.resolve(output)))!==root)throw Error('Save the batch beside products.json so photo paths remain portable');
 const batch={schemaVersion:1,expectedMasterHash:api.hash(fs.readFileSync(path.join(master,'master.json'))),source,batchId,reviewed:false,additions,photos};
 fs.writeFileSync(output,JSON.stringify(batch,null,2)+'\n',{flag:'wx'});console.log('Prepared draft:',additions.length,'new executions,',photos.length,'gallery additions. Review data and photo order before setting reviewed=true.');
}try{run()}catch(e){console.error('INTAKE BLOCKED: '+e.message);process.exitCode=1}
