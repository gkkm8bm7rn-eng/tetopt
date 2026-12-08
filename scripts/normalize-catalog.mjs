// Maintenance v2: legacy scripts must not use obsolete catalog paths.
import {existsSync as _releaseGuardExists,readFileSync as _releaseGuardRead} from 'node:fs';
const _releaseGuardMarker=new URL('../data/current-public-release.json',import.meta.url),_releaseGuardApp=new URL('../app.js',import.meta.url);
if(_releaseGuardExists(_releaseGuardMarker)||(_releaseGuardExists(_releaseGuardApp)&&_releaseGuardRead(_releaseGuardApp,'utf8').includes('data/releases/')))throw Error('RELEASE BLOCKED: use scripts/release-maintenance-v2.cjs and the active snapshot');

import { readFile, readdir } from 'node:fs/promises';

const dataRoot = new URL('../data/', import.meta.url);
const detailPaths = (await readdir(new URL('details/', dataRoot))).filter(name => /^\d+\.json$/.test(name)).sort().map(name => 'details/' + name);
const packagingPattern = /\d+\s*(?:шт\.?|штук)\s*(?:в\s*(?:\d+\s*(?:[-–—]\s*х)?\s*)?)?(?:упаковк[а-яёa-z]*|уп\.?)/iu;
const ignoredNameWords = new Set(['стул', 'кресло', 'стол', 'обеденный', 'барный', 'офисное', 'мягкое', 'сиденье', 'сидение', 'chair', 'iron', 'soft', 'fashion']);
const colorWords = ['бел', 'черн', 'сер', 'беж', 'корич', 'орех', 'натурал', 'олив', 'зел', 'син', 'голуб', 'бирюз', 'корал', 'лаванд', 'желт', 'крем', 'песоч', 'коф', 'изумруд', 'светло', 'темно'];

const readJson = async path => JSON.parse(await readFile(new URL(path, dataRoot), 'utf8'));
const stripPackaging = value => String(value ?? '')
  .replace(/\(\s*\d+\s*(?:шт\.?|штук)\s*(?:в\s*(?:\d+\s*(?:[-–—]\s*х)?\s*)?)?(?:упаковк[а-яёa-z]*|уп\.?)\s*\)/giu, ' ')
  .replace(/,\s*\d+\s*(?:шт\.?|штук)\s*(?:в\s*(?:\d+\s*(?:[-–—]\s*х)?\s*)?)?(?:упаковк[а-яёa-z]*|уп\.?)\s*\)/giu, ')')
  .replace(/(?:\s*[\[(/,-]?\s*)\d+\s*(?:шт\.?|штук)\s*(?:в\s*(?:\d+\s*(?:[-–—]\s*х)?\s*)?)?(?:упаковк[а-яёa-z]*|уп\.?)/giu, ' ')
  .replace(/\s+/g, ' ').trim();
const hasPackaging = value => packagingPattern.test(value || '');
const modelCode = value => {
  const match = String(value ?? '').match(/\(\s*мод\.?\s*([^)]+)\)/iu);
  return match ? match[1].toLocaleLowerCase('ru-RU').replace(/[^a-zа-яё0-9]+/giu, '') : '';
};
const nameKey = value => stripPackaging(value).toLocaleLowerCase('ru-RU').replace(/ё/gu, 'е')
  .replace(/\([^)]*\)/g, ' ').replace(/\b\d+\b/gu, ' ').replace(/[^a-zа-яё]+/giu, ' ')
  .split(/\s+/).filter(Boolean).filter(word => !ignoredNameWords.has(word)).sort().join(' ');
const dimensions = value => {
  const match = String(value ?? '').match(/(\d+(?:[.,]\d+)?)\s*[хx×*]\s*(\d+(?:[.,]\d+)?)\s*[хx×*]\s*(\d+(?:[.,]\d+)?)/iu);
  return match ? match.slice(1).map(part => Number(part.replace(',', '.'))) : null;
};
const dimensionsClose = (left, right) => left && right && left.length === right.length && left.every((size, index) => Math.abs(size - right[index]) <= 1);
const constructionKey = product => {
  const text = [product.name, ...(product.variants || []).map(variant => `${variant.specs || ''} ${variant.label || ''}`)].join(' ').toLocaleLowerCase('ru-RU');
  const wheels = /кол[её]с/iu.test(text.replace(/без\s+кол[её]с[а-яё]*/giu, ''));
  return [
    /опора\s*360|(?:поворотн|вращающ)[а-яё]*/iu.test(text) ? 'swivel' : '',
    /полоз[а-яё]*/iu.test(text) ? 'runners' : '',
    wheels ? 'casters' : /крестовин/iu.test(text) ? 'cross' : '',
    /без\s+подлокотник[а-яё]*/iu.test(text) ? 'no-armrests' : '',
    /с\s+подлокотник[а-яё]*/iu.test(text) ? 'armrests' : '',
    /(?:раскладн|складн)[а-яё]*/iu.test(text) ? 'folding' : ''
  ].filter(Boolean).join('|') || 'standard';
};
const variantKey = variant => {
  const text = String(variant.specs || variant.label || '').toLocaleLowerCase('ru-RU').replace(/ё/gu, 'е').replace(/barkhat/giu, 'бархат').replace(/torquoise/giu, 'бирюзовый');
  const hlr = text.match(/hlr\s*(\d+)/iu)?.[1];
  const size = dimensions(text)?.join('x') || '';
  const colors = colorWords.filter(word => text.includes(word)).join('|');
  return `${hlr ? `hlr${hlr}` : size}:${colors}`;
};
const variantLabelKey = variant => String(variant.label || '').toLocaleLowerCase('ru-RU').replace(/ё/gu, 'е').replace(/[^a-zа-яё0-9]+/giu, ' ').replace(/\s+/g, ' ').trim();
const variantsEquivalent = (left, right) => variantKey(left) === variantKey(right) && (dimensionsClose(dimensions(left.specs || left.label), dimensions(right.specs || right.label)) || (variantLabelKey(left) && variantLabelKey(left) === variantLabelKey(right)));

function confirmedPairs(products) {
  const pairs = [];
  const unpackaged = products.filter(product => !hasPackaging(product.name));
  for (const packaged of products.filter(product => hasPackaging(product.name))) {
    for (const plain of unpackaged) {
      if (nameKey(packaged.name) !== nameKey(plain.name) || constructionKey(packaged) !== constructionKey(plain)) continue;
      const sameCode = modelCode(packaged.name) && modelCode(packaged.name) === modelCode(plain.name);
      const sameVariant = packaged.variants.some(left => plain.variants.some(right => variantsEquivalent(left, right)));
      if (sameCode || sameVariant) pairs.push([packaged.id, plain.id]);
    }
  }
  return pairs;
}

// Similarity is a review suggestion. Even a matching supplier model number
// may represent two different constructions, colors or pack sizes.
const index = await readJson('catalog-index.json');
const seen = new Set();
for (const path of detailPaths) {
  const shard = await readJson(path);
  for (const product of Object.values(shard.products)) {
    if (seen.has(product.id)) throw new Error('Duplicate model ' + product.id);
    seen.add(product.id);
  }
}
if (seen.size !== index.products.length || index.products.some(p => !seen.has(p.id))) {
  throw new Error('Index and detail model sets differ');
}
console.log(JSON.stringify({shards: detailPaths.length, proposals: confirmedPairs(index.products)}));
