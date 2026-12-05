'use strict';
// Regression guard for the shared TETOpt product-card contract.
// Run with: node scripts/check-card-layout.cjs
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const ROOT = path.resolve(__dirname, '..');
const read = name => fs.readFileSync(path.join(ROOT, name), 'utf8');
const sourceNames = JSON.parse(read('styles/manifest.json')).sources;
const compiled = sourceNames.map(name => '/* Source: ' + name + ' */\n' + read(name)).join('\n');
assert.equal(read('storefront.css'), compiled, 'Published CSS must exactly match source cascade');
const css = read('ui.css');
const axes = read('axes.css');
const js = read('variants.js');
assert(css.includes('.product-card .product-info{display:flex;flex-direction:column;flex:1 1 auto'),
  'Card body must stretch vertically');
assert(css.includes('.product-card .product-bottom{margin-top:auto'),
  'Card actions must stay at the bottom');
assert(!css.includes('height:clamp(272px,calc((100vh - 128px)/2),340px)'),
  'Fixed card heights must not hide content');
assert(css.includes('grid-template-columns:repeat(5,minmax(0,1fr))'),
  'Five visible options per variant row');
assert(css.includes('white-space:normal!important;overflow:visible!important;text-overflow:clip!important'),
  'Long product titles and specifications must not be truncated');
assert(axes.includes('.dual-axes-compact{display:flex;align-items:flex-start;flex-wrap:wrap'),
  'Independent fabric and frame options must wrap');
const start = js.indexOf('function variantChoices(');
const end = js.indexOf('\nconst isSoldOut=', start);
assert(start >= 0 && end > start, 'Variant renderer must be present');
// Isolate only the real card variant renderer; dependencies are stable test doubles.
const choice = new Function(
  'choiceOptions', 'escapeAttr', 'escapeHtml', 'choiceLabel', 'swatchPaint', 'variantLabel',
  js.slice(start, end) + '\nreturn variantChoices;'
)(
  (product, selected) => product.variants.map(variant => ({
    variant, presentation: {colors: ['#abcdef']},
    active: variant.sourceId === selected.sourceId, sameColor: false
  })),
  String, String, variant => String(variant.sourceId),
  colors => colors[0], variant => String(variant.sourceId)
);
for (const count of [1, 2, 5, 6, 9, 10, 11, 12, 20]) {
  const product = {id: 'test-product', variants: Array.from(
    {length: count}, (_, i) => ({sourceId: i + 1, specs: 'Test specification'})
  )};
  for (const selected of [1, count]) {
    const current = product.variants[selected - 1];
    const card = choice(product, current, 'card');
    const detail = choice(product, current, 'detail');
    const visible = (card.match(/class="card-swatch /g) || []).length;
    const all = (detail.match(/class="variant-swatch-option /g) || []).length;
    const expected = count < 2 ? 0 : count > 10 ? 9 : count;
    assert.equal(visible, expected, 'Compact variant count ' + count);
    assert.equal(all, count < 2 ? 0 : count, 'Full variant count ' + count);
    assert.equal((card.match(/class="card-more-variants"/g) || []).length,
      count > 10 ? 1 : 0, 'Detail shortcut ' + count);
    if (count > 10) {
      assert(card.includes('data-card-variant="' + selected + '"'),
        'Active option must remain visible');
      assert(card.includes('+' + (count - 9)), 'Remaining option count');
      assert(card.includes('data-open="' + product.id + '"'),
        'Detail shortcut must open product');
    }
  }
}
console.log('PASS: stable card layout, full variant access and release CSS');

 // Guard the real default storefront ordering, including new variants in old models.
const app=read('app.js');
const arrivalStart=app.indexOf('const OCTOBER_ADDITIONAL_NEW_IDS=');
const arrivalEnd=app.indexOf('function productCategoryButton(',arrivalStart);
assert(arrivalStart>=0 && arrivalEnd>arrivalStart,'New-arrival ordering implementation present');
const order=new Function('categoryCodes',app.slice(arrivalStart,arrivalEnd)+'\nreturn {arrivalPriority,featuredCompare,diversifyFeatured};')(p=>[p.category||'1']);
const index=JSON.parse(read('data/catalog-index.json'));
const policy=JSON.parse(read('data/catalog-policy.json'));
const products=index.products.map((p,i)=>({...p,_index:i,variants:p.variants.filter(v=>!v.mediaReviewHold&&!Object.hasOwn(policy.aliases,String(v.sourceId)))})).filter(p=>p.variants.length);
const ranked=order.diversifyFeatured([...products].sort(order.featuredCompare));
assert.equal(ranked.length,products.length);
assert.equal(new Set(ranked.map(p=>p.id)).size,products.length);
for(let i=1;i<ranked.length;i++)assert(order.arrivalPriority(ranked[i-1]).tier>=order.arrivalPriority(ranked[i]).tier,'New arrivals must stay above older assortment');
const old={id:'old',_index:0,variants:[{sourceId:1}]};
const mixed={id:'mixed',_index:1,variants:[{sourceId:2},{sourceId:50000,isNew:true}]};
const fresh={id:'fresh',_index:2,variants:[{sourceId:50001,isNew:true}]};
assert.deepEqual([old,mixed,fresh].sort(order.featuredCompare).map(p=>p.id),['fresh','mixed','old']);
assert.equal(order.arrivalPriority({variants:[{sourceId:60000,isNew:true,date:'2000-01-01'}]}).tier,2,'New flag must not expire by date');
console.log('PASS: new-arrival priority, mixed cards, category diversification and persistent new flags');
