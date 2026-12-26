// Run against a static copy on loopback. Keep native scroll regions intact.
import assert from 'node:assert/strict';
import {webkit, chromium, devices} from 'playwright';
const widths=Array.from({length:705},(_,i)=>320+i).concat(1280,1366,1440,1920,2560);
async function run(name){
  const browser=await ({webkit,chromium})[name].launch();
  try{
    const context=await browser.newContext({...devices[name==='webkit'?'iPhone 13':'Pixel 5'],serviceWorkers:'block',reducedMotion:'reduce'});
    const page=await context.newPage();
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('**/*',r=>new URL(r.request().url()).hostname==='127.0.0.1'?r.continue():r.abort());
    await page.goto('http://127.0.0.1:8765/?tetopt_internal=on',{waitUntil:'domcontentloaded'});
    await page.locator('#productGrid .product-card').first().waitFor();
    await page.evaluate(()=>document.fonts.ready);
    const meta=await page.locator('meta[name=viewport]').getAttribute('content');
    assert.match(meta,/width=device-width/);
    assert.doesNotMatch(meta,/user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(?:\.0*)?(?:,|$)/i);
    const failures=[];
    async function sweep(stage,sizes=widths){
      const issues=new Map();
      for(const width of sizes){
        await page.setViewportSize({width,height:width>=568&&width<900?390:900});
        const data=await page.evaluate(({width,stage})=>{
          const root=document.documentElement,w=root.clientWidth,bad={};
          if(w!==width)bad.viewport=w-width;
          if(root.scrollWidth>w)bad.page=root.scrollWidth-w;
          if(parseFloat(getComputedStyle(document.querySelector('#searchInput')).fontSize)<16)bad.searchFont=1;
          const selectors=['.site-header','#cartButton','#cartCount','#searchForm','#filterToggle','#productGrid','#productGrid .product-card','#productDialog[open]','#productDetail','.detail-scroll','.detail-copy h2','.detail-sticky-actions','.gallery-stage','#cartDialog[open]','#filters'];
          for(const sel of selectors){
            for(const e of document.querySelectorAll(sel)){
              if(!e.offsetWidth||getComputedStyle(e).visibility==='hidden')continue;
              const r=e.getBoundingClientRect();
              const internal=['#cartButton','.gallery-stage'].includes(sel)||['auto','scroll'].includes(getComputedStyle(e).overflowX)?0:e.scrollWidth-e.clientWidth;
              const extra=Math.round(Math.max(-r.left,r.right-w,internal));
              if(extra>1)bad[sel]=Math.max(extra,bad[sel]||0);
            }
          }
          if((stage==='detail')!==!!document.querySelector('#productDialog[open]'))bad.dialog=1;
          return bad;
        },{width,stage});
        for(const [key,value] of Object.entries(data)){
          const item=issues.get(key)||{first:width,count:0,max:0};
          item.last=width;item.count++;item.max=Math.max(item.max,Math.abs(value));issues.set(key,item);
        }
      }
      console.log('WIDTH',name,stage,sizes.length,JSON.stringify(Object.fromEntries(issues)));
      if(issues.size)failures.push(stage);
    }
    await sweep('catalog');
    await page.setViewportSize({width:390,height:844});
    await page.locator('#searchInput').fill('M-24226');
    await page.locator('#searchForm .search-submit').click();
    await sweep('search');
    await page.setViewportSize({width:390,height:844});
    await page.locator('#productGrid .product-image-stage').first().click();
    await page.locator('#productDialog[open] h2').filter({hasText:'M-24226'}).waitFor();
    await sweep('detail');
    await page.setViewportSize({width:390,height:844});
    await page.locator('#productDialog .dialog-close').click();
    await page.locator('#productDialog').waitFor({state:'hidden'});
    await sweep('closed');
    assert.deepEqual(errors,[]);
    assert.deepEqual(failures,[]);
  }finally{await browser.close()}
}
const results=await Promise.allSettled(process.argv.slice(2).map(run));
for(const r of results)if(r.status==='rejected'){console.error(r.reason);process.exitCode=1}
