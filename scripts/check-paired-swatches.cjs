'use strict';
// A source variant is a purchasable SKU. Never expose independent fabric/frame controls.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
const js=read('variants.js');
assert.doesNotMatch(js,/\b(?:productAxisModel|axisModel|axisControls|axisVariant|selectAxis)\b|data-axis(?:-value)?=|hard-axis|class="dual-axes/,'Legacy independent color controls are forbidden');
assert.match(js,/selectors=variantChoices\(product,variant\)/,'Catalog cards must use SKU choices');
assert.match(js,/selectors=variantChoices\(product,variant,'detail'\)/,'Detail must use the same SKU choices');
assert.doesNotMatch(read('axes.css'),/\.axis-swatch\.hard-axis\s*\{[^}]*border-radius\s*:\s*5px/);
const base=read('app.js').match(/DATA_BASE\s*=\s*['"]([^'"]+)['"]/);
assert(base,'Active catalog path not found');
const catalog=JSON.parse(read(base[1]+'catalog-index.json'));
const context=vm.createContext({window:{matchMedia:()=>({matches:false})},document:{addEventListener(){}},console:{info(){}},escapeAttr:String,escapeHtml:String,variantLabel:v=>v.label||v.specs||'',articleText:v=>String(v.article||v.sourceId)});
vm.runInContext(js,context);
const ids=(html,attr)=>Array.from(html.matchAll(new RegExp(attr+'="([^"]+)"','g')),m=>m[1]);
let tested=0,pairs=0,textChoices=0;
for(const p of catalog.products){
  if(p.variants.length<2)continue;
  const expected=p.variants.map(v=>String(v.sourceId));
  assert.equal(new Set(expected).size,expected.length,p.id);
  for(const v of p.variants){
    const show=context.variantPresentation(v);
    const card=context.variantChoices(p,v,'card');
    const detail=context.variantChoices(p,v,'detail');
    assert.doesNotMatch(card+detail,/data-axis=|axis-swatch|dual-axes|hard-axis/,p.id);
    assert.deepEqual(ids(detail,'data-variant'),expected,p.id+' all real variants selectable');
    const visible=ids(card,'data-card-variant');
    assert(visible.includes(String(v.sourceId)),p.id+' selected execution visible');
    assert(visible.every(s=>expected.includes(s))&&new Set(visible).size===visible.length,p.id);
    if(show.colors.length>1){
      assert.match(context.swatchPaint(show.colors),/^linear-gradient\(135deg,/);
      const button=detail.match(new RegExp('<button[^>]*data-variant="'+v.sourceId+'"[^>]*>'))?.[0]||'';
      assert(button.includes('variant-swatch-option')&&button.includes('composite')&&button.includes('linear-gradient(135deg,'),p.id+' composite '+v.sourceId);
      pairs++;
    }else if(!show.colors.length)textChoices++;
    tested++;
  }
}
const chilly=catalog.products.find(p=>p.id==='model-128');
assert(chilly&&chilly.variants.length>=3);
for(const v of chilly.variants)assert.equal(context.variantPresentation(v).colors.length,2,'Chilly must show upper/base pair');
const synthetic={id:'synthetic',variants:[{sourceId:1,axes:{soft:{label:'бежевый',hex:'#cbbb9f'},hard:{label:'черный',hex:'#171717'}}},{sourceId:2,axes:{soft:{label:'зеленый',hex:'#55745b'},hard:{label:'натуральный',hex:'#b99b71'}}},{sourceId:3,axes:{soft:{label:'бежевый',hex:'#cbbb9f'},hard:{label:'натуральный',hex:'#b99b71'}}}]};
assert.deepEqual(ids(context.variantChoices(synthetic,synthetic.variants[0],'detail'),'data-variant'),['1','2','3']);
assert.equal(context.swatchPaint(context.variantPresentation(synthetic.variants[0]).colors),'linear-gradient(135deg,#cbbb9f 0%, #cbbb9f 50%,#171717 50%, #171717 100%)');
console.log(JSON.stringify({status:'PASS',models:catalog.products.length,allVariants:catalog.products.reduce((n,p)=>n+p.variants.length,0),selectableVariantsChecked:tested,pairedChoices:pairs,textChoices}));
