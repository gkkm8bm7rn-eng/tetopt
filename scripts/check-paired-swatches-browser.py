import json, pathlib, os, threading, functools
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parent.parent
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
server=None
base=os.environ.get('STOREFRONT_TEST_URL')
if not base:
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root)))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f'http://127.0.0.1:{server.server_port}/'
if not base.endswith('/'):base+='/'
with sync_playwright() as pw:
    for engine,width in [('chromium',390),('chromium',1440),('webkit',320),('webkit',390)]:
        browser=getattr(pw,engine).launch()
        context=browser.new_context(viewport={'width':width,'height':844},has_touch=width<641,is_mobile=width<641,service_workers='allow')
        errors=[]
        page=context.new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(base,wait_until='domcontentloaded')
        page.wait_for_function('typeof state!=="undefined"&&state.products.length>0',timeout=45000)
        result=page.evaluate('''()=>{
            const root=document.createElement('template'),legacy='.axis-swatch,.dual-axes,[data-axis],.hard-axis';
            let checked=0,variants=0,composites=0;
            for(const p of state.products){
                const original=p._selected;
                const selected=currentVariant(p,p._selected);
                root.innerHTML=cardTemplate(p);
                if(root.content.querySelector(legacy))throw Error('Legacy card '+p.id);
                if(p.variants.length>1){
                    const expected=p.variants.map(v=>String(v.sourceId));
                    const actual=[...root.content.querySelectorAll('[data-card-variant]')].map(e=>e.dataset.cardVariant);
                    if(!actual.includes(String(selected.sourceId))||actual.some(id=>!expected.includes(id))||new Set(actual).size!==actual.length)throw Error('Card execution '+p.id);
                    root.innerHTML=variantChoices(p,selected,'detail');
                    if(root.content.querySelector(legacy))throw Error('Legacy detail '+p.id);
                    const all=[...root.content.querySelectorAll('[data-variant]')];
                    if(JSON.stringify(all.map(e=>e.dataset.variant))!==JSON.stringify(expected))throw Error('Missing execution '+p.id);
                    for(let i=0;i<all.length;i++){
                        if(variantPresentation(p.variants[i]).colors.length>1){
                            if(!all[i].classList.contains('composite')||!all[i].style.getPropertyValue('--swatch').includes('linear-gradient(135deg,'))throw Error('Split color '+p.id);
                            composites++;
                        }
                    }
                    variants+=all.length;
                }
                p._selected=original;checked++;
            }
            return {checked,variants,composites};
        }''')
        assert result['checked']>500 and result['composites']>0,result
        # The exact Chilly card from the report: render via the genuine card template
        # in the real catalog DOM, then exercise the existing click handler.
        sample=page.evaluate('''()=>{
            const p=state.products.find(p=>p.id==='model-128');
            p._selected=p.variants[0].sourceId;
            document.querySelector('#productGrid').innerHTML=cardTemplate(p);
            return p.variants.map(v=>({sid:String(v.sourceId),image:v.primaryImage,price:v.wholesalePrice,article:v.article}));
        }''')
        assert len(sample)>=3
        card=page.locator('#productGrid .product-card')
        assert card.locator('.card-swatch.composite').count()==len(sample)
        assert card.locator('.axis-swatch,.dual-axes,[data-axis]').count()==0
        for item in sample:
            btn=card.locator('[data-card-variant="'+item['sid']+'"]')
            assert btn.count()==1
            shape=btn.evaluate('e=>({radius:getComputedStyle(e).borderTopLeftRadius,width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,background:getComputedStyle(e).backgroundImage})')
            assert shape['radius']=='50%' and abs(shape['width']-shape['height'])<1 and 'linear-gradient' in shape['background'],shape
            btn.click()
            page.wait_for_function('sid=>String(state.products.find(p=>p.id==="model-128")._selected)===sid',arg=item['sid'])
            assert card.locator('.quick-add').get_attribute('data-source')==item['sid']
            assert card.locator('.product-image-stage img').evaluate('e=>e.src')==page.evaluate('p=>new URL(imageUrl(p),location.href).href',item['image']),item
            assert card.locator('.product-price').inner_text()==page.evaluate('n=>money(n)',item['price'])
        detail=context.new_page()
        detail.on('pageerror',lambda e:errors.append(str(e)))
        detail.goto(base+'#product=model-128&variant='+sample[0]['sid'],wait_until='domcontentloaded')
        detail.wait_for_function('''()=>document.querySelector('#productDialog')?.open&&document.querySelector('#productDetail [data-detail-id]')?.dataset.detailId==='model-128' ''',timeout=45000)
        assert detail.locator('#productDetail .variant-swatch-option.composite').count()==len(sample)
        assert detail.locator('#productDetail .axis-swatch,#productDetail .dual-axes,#productDetail [data-axis]').count()==0
        for item in sample:
            detail.locator('#productDetail [data-variant="'+item['sid']+'"]').click()
            detail.wait_for_function('''sid=>document.querySelector('#productDetail [data-variant="'+sid+'"]')?.getAttribute('aria-pressed')==='true'&&document.querySelector('#productDetail [data-add]')?.dataset.source===sid''',arg=item['sid'],timeout=30000)
            assert detail.locator('#productDetail .detail-price').inner_text()==detail.evaluate('n=>money(n)',item['price'])
            detail.wait_for_function('''p=>{const im=document.querySelector('#galleryMain');return im&&im.complete&&im.naturalWidth>0&&new URL(im.src).pathname.endsWith('/'+p)}''',arg=item['image'],timeout=30000)
        sid=sample[-1]['sid']
        detail.locator('#productDetail [data-add]').click()
        assert detail.evaluate('sid=>state.cart[sid]===1',sid)
        # WebKit reports cross-origin telemetry rejection as pageerror even after successful UI checks.
        telemetry=[e for e in errors if e.strip()=='/cloudflareinsights.com/cdn-cgi/rum due to access control checks.']
        unexpected=[e for e in errors if e not in telemetry]
        if telemetry:print('External analytics CORS warnings:',len(telemetry),flush=True)
        assert not unexpected,unexpected
        print(engine,width,'PASS all catalog cards, all detail choices, Chilly circles and split colors, exact selection/price/photo/cart',result,flush=True)
        context.close()
        browser.close()
if server:server.shutdown()
