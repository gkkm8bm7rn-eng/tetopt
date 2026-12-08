'use strict';
// Test a served, materialized candidate, including the actual service worker.
const {chromium,webkit}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const upstream=process.env.STOREFRONT_TEST_URL?.replace(/\/?$/,'/'),root=path.resolve(process.env.STOREFRONT_TEST_ROOT||process.cwd());let base;
// Stop the real test origin instead of setOffline(): WebKit automation rejects
// even literal SW responses under that flag (microsoft/playwright#42775).
const server=http.createServer(async(req,res)=>{try{
 if(upstream){const reply=await fetch(new URL(req.url.slice(1),upstream)),b=Buffer.from(await reply.arrayBuffer()),headers=Object.fromEntries(reply.headers);delete headers['content-encoding'];delete headers['transfer-encoding'];headers['content-length']=b.length;res.writeHead(reply.status,headers);res.end(b);return}
 const pathname=decodeURIComponent(new URL(req.url,'http://localhost').pathname),file=path.resolve(root,'.'+pathname+(pathname.endsWith('/')?'index.html':''));
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.writeHead(404);res.end();return}
 const type={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.webp':'image/webp','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.woff2':'font/woff2'}[path.extname(file)]||'application/octet-stream';res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-store'});fs.createReadStream(file).pipe(res);
 }catch(e){res.writeHead(502);res.end(String(e))}});
const start=port=>new Promise((resolve,reject)=>{server.once('error',reject);server.listen(port,'127.0.0.1',()=>{server.removeListener('error',reject);resolve()})});
const stop=()=>new Promise(resolve=>{server.closeAllConnections();server.close(resolve)});
async function run(){await start(0);const port=server.address().port;base='http://127.0.0.1:'+port+'/';try{for(const [engine,width] of [[chromium,1440],[chromium,390],[webkit,320],[webkit,390]]){
 const browser=await engine.launch({headless:true}),context=await browser.newContext({viewport:{width,height:844},isMobile:width<641,hasTouch:width<641,serviceWorkers:'allow'});
 try{
 const errors=[],failed=[];context.on('page',p=>{p.on('pageerror',e=>errors.push(String(e)));p.on('response',r=>{if(r.url().startsWith(base)&&r.status()>=400)failed.push(r.status()+' '+r.url())})});
 const page=await context.newPage();await page.goto(base,{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>typeof state!=='undefined'&&state.products.length>0);
 const marker=await (await context.request.get(base+'data/current-public-release.json')).json();
 const workerText=await (await context.request.get(base+'sw.js')).text(),shell=workerText.match(/const SHELL_VERSION="([^"]+)";/)?.[1];assert(shell,'Missing shell version');assert.equal(await page.evaluate(()=>DATA_BASE),'./data/releases/'+marker.epoch+'/');
 const summary=await page.evaluate(()=>{
   const tpl=document.createElement('template');let variants=0,composites=0;
   for(const p of state.products){const selected=currentVariant(p,p._selected);tpl.innerHTML=cardTemplate(p);if(tpl.content.querySelector('.axis-swatch,.dual-axes,[data-axis],.hard-axis'))throw Error('Legacy card '+p.id);
     tpl.innerHTML=variantChoices(p,selected,'detail');if(tpl.content.querySelector('.axis-swatch,.dual-axes,[data-axis],.hard-axis'))throw Error('Legacy detail '+p.id);
     if(p.variants.length>1){const choices=[...tpl.content.querySelectorAll('[data-variant]')];if(JSON.stringify(choices.map(e=>e.dataset.variant))!==JSON.stringify(p.variants.map(v=>String(v.sourceId))))throw Error('Missing execution '+p.id);
       choices.forEach((e,i)=>{if(variantPresentation(p.variants[i]).colors.length>1){if(!e.classList.contains('composite')||!e.style.getPropertyValue('--swatch').includes('linear-gradient(135deg,'))throw Error('Split color '+p.id);composites++}})}variants+=p.variants.length;
   }return {models:state.products.length,variants,composites};
 });assert.equal(summary.models,marker.counts.models);assert.equal(summary.variants,marker.counts.variants);assert(summary.composites>0);
 // Exercise real card handlers and every execution of the Chilly sample.
 const sample=await page.evaluate(()=>{const p=state.products.find(p=>p.id==='model-128');p._selected=p.variants[0].sourceId;document.querySelector('#productGrid').innerHTML=cardTemplate(p);return p.variants.map(v=>({sid:String(v.sourceId),image:v.primaryImage,price:v.wholesalePrice,article:v.article}))});
 for(const v of sample){const button=page.locator('#productGrid [data-card-variant="'+v.sid+'"]');const shape=await button.evaluate(e=>({radius:getComputedStyle(e).borderTopLeftRadius,w:e.getBoundingClientRect().width,h:e.getBoundingClientRect().height}));assert.equal(shape.radius,'50%');assert(Math.abs(shape.w-shape.h)<1);await button.click();await page.waitForFunction(sid=>String(state.products.find(p=>p.id==='model-128')._selected)===sid,v.sid);assert.equal(await page.locator('#productGrid .quick-add').getAttribute('data-source'),v.sid);assert.equal(await page.locator('#productGrid .product-price').innerText(),await page.evaluate(n=>money(n),v.price));}
 const detail=await context.newPage();await detail.goto(base+'#product=model-128&variant='+sample[0].sid);await detail.waitForFunction(()=>document.querySelector('#productDialog')?.open&&document.querySelector('#productDetail [data-detail-id]')?.dataset.detailId==='model-128');
 for(const v of sample){await detail.locator('#productDetail [data-variant="'+v.sid+'"]').click();await detail.waitForFunction(sid=>document.querySelector('#productDetail [data-add]')?.dataset.source===sid,v.sid);assert.equal(await detail.locator('#productDetail .detail-price').innerText(),await detail.evaluate(n=>money(n),v.price));await detail.waitForFunction(p=>{const im=document.querySelector('#galleryMain');return im?.complete&&im.naturalWidth>0&&new URL(im.src).pathname.endsWith('/'+p)},v.image)}
 const last=sample.at(-1);await detail.locator('#productDetail [data-add]').click();assert.equal(await detail.evaluate(sid=>state.cart[sid],last.sid),1);
 const thumbs=detail.locator('#productDetail [data-image]');if(await thumbs.count()>1){await thumbs.nth(1).click();await detail.waitForFunction(()=>{const im=document.querySelector('#galleryMain');return im.complete&&im.naturalWidth>0})}
 await detail.locator('[data-close-dialog]').click();await detail.locator('#cartButton').click();assert((await detail.locator('#cartItems').innerText()).includes(await detail.evaluate(n=>money(n),last.price)));await detail.locator('[data-close-cart]').click();
 await detail.locator('#searchInput').fill(String(last.article));await detail.waitForFunction(a=>state.filtered.some(p=>p.variants.some(v=>String(v.article)===a)),String(last.article));
 await detail.locator('#searchInput').fill('');if(width>=641){const category=detail.locator('.category-primary [data-main-category]').nth(1);const id=await category.getAttribute('data-main-category');await category.click();assert.equal(await detail.evaluate(()=>state.categoryMain),id)}else{await detail.locator('[data-mobile-category-toggle]').first().click();const button=detail.locator('.mobile-category-panel:not([hidden]) [data-category-code],.mobile-category-panel:not([hidden]) [data-main-category]').first();await button.click();assert.notEqual(await detail.evaluate(()=>state.categoryMain),'all')}
 await page.evaluate(()=>resetFilters());await page.waitForFunction(()=>navigator.serviceWorker.controller!==null,null,{timeout:45000});
 const active=await page.evaluate(async()=>{const r=await navigator.serviceWorker.ready;return {scope:r.scope,caches:await caches.keys()}});assert(active.caches.some(n=>n.endsWith(shell)),'Current snapshot cache missing');
 if(process.env.SCREENSHOT_DIR){fs.mkdirSync(process.env.SCREENSHOT_DIR,{recursive:true});await page.screenshot({path:path.join(process.env.SCREENSHOT_DIR,engine.name()+'-'+width+'.png'),fullPage:false})}
 console.log(engine.name(),width,'PASS live interactions; checking offline navigation');
 await stop();await assert.rejects(fetch(base,{signal:AbortSignal.timeout(2000)}));await page.reload();await page.waitForFunction(()=>typeof state!=='undefined'&&state.products.length>0);await page.goto(base+'#product=model-128&variant='+last.sid);await page.reload();await page.waitForFunction(()=>document.querySelector('#productDialog')?.open);assert.equal(await page.locator('#productDetail .detail-price').innerText(),await page.evaluate(n=>money(n),last.price));await start(port);
 const unexpected=errors.filter(e=>!e.includes('cloudflareinsights.com'));assert.deepEqual(unexpected,[]);assert.deepEqual(failed,[]);console.log(engine.name(),width,'PASS',JSON.stringify(summary),'selection, prices, galleries, cart, search, categories, deep links, current worker, offline reload');
 }finally{await context.close();await browser.close()}
}}finally{if(server.listening)await stop()}}
run().catch(e=>{console.error(e);process.exitCode=1});
