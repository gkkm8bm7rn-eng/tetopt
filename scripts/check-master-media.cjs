'use strict';
const fs=require('node:fs'),path=require('node:path'),sharp=require('sharp'),api=require('./master-catalog.cjs');
async function run(){const snapshot=process.argv[2]==='--snapshot',root=process.argv[snapshot?3:2];let entries;
 if(snapshot){const s=require('./release-maintenance-v2.cjs').readSnapshot(root,process.argv[4],true);entries=[...s.mediaHashes].map(([p,sha256])=>[p,{sha256,bytes:fs.statSync(path.join(root,p)).size}])}else entries=Object.entries(api.load(root).media);let count=0;
 for(let i=0;i<entries.length;i+=8)await Promise.all(entries.slice(i,i+8).map(async([p,v])=>{const file=path.join(root,p),b=fs.readFileSync(file);if(api.hash(b)!==v.sha256||b.length!==v.bytes)throw Error('Photo checksum mismatch '+p);try{const meta=await sharp(b,{failOn:'warning'}).metadata();if(!meta.width||!meta.height)throw Error('Missing dimensions');await sharp(b,{failOn:'warning'}).raw().toBuffer();count++}catch(e){throw Error('Invalid photo '+p+': '+e.message)}}));
 console.log('PASS full image decoding and SHA-256:',count,'photos');
}run().catch(e=>{console.error(e.message);process.exitCode=1});
