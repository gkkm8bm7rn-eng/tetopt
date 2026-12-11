/* One immutable catalog snapshot and matching shell. Never mix revisions. */
const SHELL_VERSION="20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1";
const RESOURCES=[
  {
    "url": "index.html?release=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "key": "index.html",
    "sha256": "ba13ea9e1a01bd5362fb0966bc44de30a5186fa920d50a46b12b23a7924510b1"
  },
  {
    "url": "storefront.css?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "sha256": "ae7b5bb66bb567907df81c109260eaf3a92b35b9b48b6baa6e5a69cf800973e3"
  },
  {
    "url": "media-policy.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "sha256": "2011a7c048ea170fb4820f27695d238911097e90188fefa5d85b290d64bc3d65"
  },
  {
    "url": "variants.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "sha256": "77e32986ad0dcce3cc0d9683e435145b20b0d2de5333db0308d77f9c7545f432"
  },
  {
    "url": "app.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "sha256": "bd33d5f06c36733a6846adb5b78a8604a014f35f7d4f7739fa7467cca4ffd225"
  },
  {
    "url": "search-fallback.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "sha256": "4cc7168e260f63ebe0ecfa67ac2c16016bbb8049bb3c19d8d44b6db8a73f236e"
  },
  {
    "url": "cart-feedback.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-share-preview-v1",
    "sha256": "a32a6186b0708cfdcff6cf7028ea50e41df9148c36e7753fc308a5cf10a5fd28"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/catalog-index.json",
    "sha256": "48abf53b58ce9fb361dee4bdda036007bfa9190144081645e1cd605581fc472d"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/catalog-routing.json",
    "sha256": "fee78d11890615dd0d0af3e3573421322e3c86050869e80da5cc3972c1f7ba53"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/category-assignments.json",
    "sha256": "302a549e4196a561eed5283aab6f189e79961fcd25f36f9d4cea66bff1d6bc0a"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/001.json",
    "sha256": "0845847f1df0ea1ffcebaa3bb64d76dfe04a45d392ee2d7aa5d4d61f0441e82f"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/002.json",
    "sha256": "218108a2188de9f8618b9c3e9d027bba072f7f8d26e835b21063215846783d90"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/003.json",
    "sha256": "aa541e308472a901dac7adcc7e6e70a0aeb99b10c5a33940154e8a22a9c43a3e"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/004.json",
    "sha256": "1fb4c5852ed74acec2b0cf59046ec6eaef1e2e3645c6b27bec9a44f0f41731d0"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/005.json",
    "sha256": "7468f6357510dcbe18276968948ef8d085e885b768a895229be023e99f582f38"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/006.json",
    "sha256": "0ff61644611fa56bc27098d05ac69a73ab7ed372e756cfaf668b591813c19de4"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/007.json",
    "sha256": "edf1c9f66fe5b80a8d45f865b2952aeaccffcf70567730d9c5edde9353005c44"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/008.json",
    "sha256": "5878ff57fc8c2b5d717a0d8514736c41c9ddc958364ff5a8aa998e61df1b6b44"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/009.json",
    "sha256": "145d081858d8cfac850ad9804262832f2ec8638686ef437ff866466d1a9d7228"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/010.json",
    "sha256": "3a3194b59e1350d604bb4dbcf83fc8a6cbc07fd3b4e0be96352e99fdc3420f8b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/011.json",
    "sha256": "4fa49020e128049787fb53a05d7f4ead06098e774a4e5412c15aacde6b402b91"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/012.json",
    "sha256": "d8fe74a1ae9fe9dfec3afe99ae5bc82560fe409cf8f9833407c10f2f328183df"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/013.json",
    "sha256": "84b4afdf7bccda1dcf525c5bd0400e81b8fd2fbad66a2e339aa3e6a05315a1c5"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/014.json",
    "sha256": "987454621ecbea647607da673c909012cb189bfa3a9b02dd952509563ae46340"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/015.json",
    "sha256": "5bba2725b3bd809bf88ab340d37f4d61c9ed2460409f7b145942ed68af4ed11b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/016.json",
    "sha256": "1d9847e31ed3f0d21b22e36d1ec6045215e17a3d28d2e0d355f31a8bc39ea22a"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/017.json",
    "sha256": "0d1cd49342e60db6f14c2894b2953d1b83223558c962b4bb9fd9c8dbb1d62525"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/018.json",
    "sha256": "83169aa92b91a726580af6306363d76c96f385c12ec53f96dea204684d8eeef6"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/019.json",
    "sha256": "a8068239c3071889c7ebc2f7a7655dfd23c4dd2eeb5f81bb4905a69b4e36936b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/020.json",
    "sha256": "c0fb7572f894cac8ba51895c079a97e05fc0f89d80ab112059ce3d0af2f52287"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/021.json",
    "sha256": "2fb02ec4b7a58674358775386e39bb2fc6da9c50af408fad37629b2847709692"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/022.json",
    "sha256": "faf906bd4050d37b9388d2257b43e0fae5072e51cf3ae8b520fcd0d9593bb042"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/023.json",
    "sha256": "1d098526dce3887a13cd7025f835d0ed34284d7f5ede5c722e0122b2a62277d3"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/024.json",
    "sha256": "82545917156a8c80b88bcbe293b97a587f748fdec0ec615b7e7cc47ca20e4d36"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/025.json",
    "sha256": "bbaf5bb47f49d73b7cb4cf8fb86d71f98fa0731db4072efb9f185de0d657d051"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/026.json",
    "sha256": "58e99e2023e66fcf50d856369d97de1f7690327ab1f1144c8603fa9f2f91a40f"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/027.json",
    "sha256": "3c600d76c3825bdae9b5075fc75178247e9ec8dc655ec54112c1be6c1f99d7aa"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/028.json",
    "sha256": "c56a2fa7d434b0181840cb78a2d3343b8f2c7bcb000129c5854df4894f2988d7"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/029.json",
    "sha256": "5236f2ed9661ec0f30935cbce11b1ca9a363f62ea8f57b3f65d1e8f4eb3daef6"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/030.json",
    "sha256": "ed9daf144b5820bf68779400356bf098faa4fe28e244b96806decf219d72fafd"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/031.json",
    "sha256": "ecc76f52e7ae2aa809905ecfc536dfda9ca246da9be6129fd53d4fcae92e1fcb"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/032.json",
    "sha256": "fc3fc478000a588ce071190a76fcd2df4ae74ae8a103f3d427e5b906aa431a80"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets/details/033.json",
    "sha256": "92d797db819d39c7f9b9753ddc774e6a6606b623dacc2496c9b5cccdb196be3b"
  }
];
const SCOPE=self.registration.scope;
const PREFIX=`storefront:${SCOPE}:`;
const SHELL_CACHE=`${PREFIX}shell:${SHELL_VERSION}`;
const IMAGE_CACHE=`${PREFIX}images:exact-v3`;
const INDEX=new URL('index.html',SCOPE).href;
const DATA_PATH=new URL('data/releases/',SCOPE).pathname;
const own=url=>url.origin===new URL(SCOPE).origin&&url.pathname.startsWith(new URL(SCOPE).pathname);
const abs=value=>new URL(typeof value==='string'?value:value.url,SCOPE).href;
const resourceKey=value=>{const u=new URL(abs(value));if(u.pathname.startsWith(DATA_PATH))u.search='';return u.href};
const approved=new Map(RESOURCES.map(x=>[resourceKey(x.url),x]));
async function timedFetch(req,options={}){const c=new AbortController(),t=setTimeout(()=>c.abort(),30000);try{return await fetch(req,{...options,signal:c.signal})}finally{clearTimeout(t)}}
async function checked(response,entry){if(!response.ok)throw Error('Incomplete release: '+entry.url);const bytes=await response.clone().arrayBuffer(),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');if(hash!==entry.sha256)throw Error('Release checksum mismatch: '+entry.url);return response}
async function exactCache(request){const key=resourceKey(request);const names=[SHELL_CACHE,...(await caches.keys()).filter(n=>n.startsWith(PREFIX+'shell:')&&n!==SHELL_CACHE).reverse()];for(const n of names){const hit=await (await caches.open(n)).match(key);if(hit)return hit}}
self.addEventListener('install',event=>event.waitUntil((async()=>{try{const cache=await caches.open(SHELL_CACHE);for(let i=0;i<RESOURCES.length;i+=6){const batch=await Promise.all(RESOURCES.slice(i,i+6).map(async entry=>[entry.key?abs(entry.key):resourceKey(entry.url),await checked(await timedFetch(abs(entry.url),{cache:'reload'}),entry)]));for(const [key,response] of batch)await cache.put(key,response)}await self.skipWaiting()}catch(e){await caches.delete(SHELL_CACHE);throw e}})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{await self.clients.claim();/* Retain previous versioned snapshots and other scopes. */})()));
async function releaseResource(request){const hit=await exactCache(request);if(hit)return hit;const entry=approved.get(resourceKey(request));if(entry)return checked(await timedFetch(request,{cache:'no-cache'}),entry);return timedFetch(request,{cache:'no-cache'})}
async function imageResource(event){const request=event.request,cache=await caches.open(IMAGE_CACHE),hit=await cache.match(request);if(hit)return hit;const response=await timedFetch(request);if(response.ok){try{await cache.put(request,response.clone());const keys=await cache.keys();await Promise.all(keys.slice(0,Math.max(0,keys.length-80)).map(k=>cache.delete(k)))}catch{}}return response}
self.addEventListener('fetch',event=>{const r=event.request;if(r.method!=='GET')return;const u=new URL(r.url);if(!own(u))return;if(r.mode==='navigate'&&(u.pathname===new URL(SCOPE).pathname||u.pathname===new URL(INDEX).pathname)){event.respondWith((async()=>await (await caches.open(SHELL_CACHE)).match(INDEX)||timedFetch(r))());return}if(u.pathname.startsWith(DATA_PATH)&&u.pathname.endsWith('.json')){event.respondWith(releaseResource(r));return}if(['style','script','font'].includes(r.destination)){event.respondWith(releaseResource(r));return}if(u.pathname.startsWith(new URL('assets/',SCOPE).pathname)&&r.destination==='image'){event.respondWith(imageResource(event));return}});
