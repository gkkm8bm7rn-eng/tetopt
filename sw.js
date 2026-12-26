/* One immutable catalog snapshot and matching shell. Never mix revisions. */
const SHELL_VERSION="20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1";
const RESOURCES=[
  {
    "url": "index.html?release=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "key": "index.html",
    "sha256": "d459f206c6ee191962272e7cb639203b303b7f3f905e6d4d8b4840a3c4d3306b"
  },
  {
    "url": "storefront.css?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "sha256": "9ad086dcc1c1b5ef488da9bae3a27fe46c7a12da25486db1ff4e75d517e991f6"
  },
  {
    "url": "media-policy.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "sha256": "2011a7c048ea170fb4820f27695d238911097e90188fefa5d85b290d64bc3d65"
  },
  {
    "url": "variants.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "sha256": "94491226abecc88d6fbf6ced402f252d1d304f2392f842b461d536aa421eadda"
  },
  {
    "url": "app.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "sha256": "40e1c5cafbf8ab2dc6d827fa1c0b91ccf8b8d9113183e9ca573b898d50cbf6f4"
  },
  {
    "url": "search-fallback.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "sha256": "4cc7168e260f63ebe0ecfa67ac2c16016bbb8049bb3c19d8d44b6db8a73f236e"
  },
  {
    "url": "cart-feedback.js?v=20261205-common-0778c05694ad1287-myt-prices-v1-25764-v2-batch-v1-1207-paired-swatches-v1-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214-catalog-card-specs-20261215-cart-v2-focus16-fluid1",
    "sha256": "a32a6186b0708cfdcff6cf7028ea50e41df9148c36e7753fc308a5cf10a5fd28"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/catalog-index.json",
    "sha256": "7ac12a4a9203aefb30468ec8639342cb13a1058edcc006bb7bdd65b87ee5555e"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/catalog-routing.json",
    "sha256": "fee78d11890615dd0d0af3e3573421322e3c86050869e80da5cc3972c1f7ba53"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/category-assignments.json",
    "sha256": "0b528c36071545d0c55ce71167c4290649a1f4639a53a5a803628c737d86f8d3"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/001.json",
    "sha256": "69446cb5b110379c3b1ede5c392dce238c003eb5aac56991c49ebe71f4b70a6f"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/002.json",
    "sha256": "5f04e7253438f009666ec482c722445cebdc4436a7d9c4b16a01fec7608d97ca"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/003.json",
    "sha256": "aa541e308472a901dac7adcc7e6e70a0aeb99b10c5a33940154e8a22a9c43a3e"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/004.json",
    "sha256": "ca9162fe0b6e9a7a2f8b346410022545ce5d61c69d4285d361827199fbe56042"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/005.json",
    "sha256": "7468f6357510dcbe18276968948ef8d085e885b768a895229be023e99f582f38"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/006.json",
    "sha256": "0ff61644611fa56bc27098d05ac69a73ab7ed372e756cfaf668b591813c19de4"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/007.json",
    "sha256": "edf1c9f66fe5b80a8d45f865b2952aeaccffcf70567730d9c5edde9353005c44"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/008.json",
    "sha256": "5878ff57fc8c2b5d717a0d8514736c41c9ddc958364ff5a8aa998e61df1b6b44"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/009.json",
    "sha256": "81c92452e1d39033d5a243e2fb9a4ea9282ed6f7d3cb2023f1516a5e77f243fe"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/010.json",
    "sha256": "1a58a68ef0af9c4a0962a5fcdde1c37a2ca45dbe1f355b9413148350c93fc560"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/011.json",
    "sha256": "51cd84e9ac0d255cfd6b96b15d783c7ed1552f8a44376df9e7f2a3aa7ce2f911"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/012.json",
    "sha256": "a450fa65131fdcd7854f12043f288d017966c75aa6081b695f29c202c1f2c4f5"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/013.json",
    "sha256": "387c4c2936414d32b2d5d83a2b91b6184dd298ee52d52a12f31bd7487cee199f"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/014.json",
    "sha256": "e7d5a12f1c3a21781cd7f14287b162ee7b5d2a1806a8254034a632142a7c7b38"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/015.json",
    "sha256": "d17d06a0384041f21472578f96294f0d4d76d0f6689dd1e9bfeb37f99f49901e"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/016.json",
    "sha256": "ff8e79bf11bee18ee36eddae967a5cda0d0975d3922e02b7d5e2c4daf3c9b4f7"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/017.json",
    "sha256": "4080e0470e5fb22fceca3460d1e2182172806fc98444fc2905cbc34b87a3c356"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/018.json",
    "sha256": "83169aa92b91a726580af6306363d76c96f385c12ec53f96dea204684d8eeef6"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/019.json",
    "sha256": "a8068239c3071889c7ebc2f7a7655dfd23c4dd2eeb5f81bb4905a69b4e36936b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/020.json",
    "sha256": "543f77274c3541ad69d1dbcf79c2b9a764d768b6987e936f87e15e644dd626eb"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/021.json",
    "sha256": "2fb02ec4b7a58674358775386e39bb2fc6da9c50af408fad37629b2847709692"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/022.json",
    "sha256": "faf906bd4050d37b9388d2257b43e0fae5072e51cf3ae8b520fcd0d9593bb042"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/023.json",
    "sha256": "1d098526dce3887a13cd7025f835d0ed34284d7f5ede5c722e0122b2a62277d3"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/024.json",
    "sha256": "82545917156a8c80b88bcbe293b97a587f748fdec0ec615b7e7cc47ca20e4d36"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/025.json",
    "sha256": "bbaf5bb47f49d73b7cb4cf8fb86d71f98fa0731db4072efb9f185de0d657d051"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/026.json",
    "sha256": "58e99e2023e66fcf50d856369d97de1f7690327ab1f1144c8603fa9f2f91a40f"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/027.json",
    "sha256": "3c600d76c3825bdae9b5075fc75178247e9ec8dc655ec54112c1be6c1f99d7aa"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/028.json",
    "sha256": "c56a2fa7d434b0181840cb78a2d3343b8f2c7bcb000129c5854df4894f2988d7"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/029.json",
    "sha256": "5236f2ed9661ec0f30935cbce11b1ca9a363f62ea8f57b3f65d1e8f4eb3daef6"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/030.json",
    "sha256": "ed9daf144b5820bf68779400356bf098faa4fe28e244b96806decf219d72fafd"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/031.json",
    "sha256": "ecc76f52e7ae2aa809905ecfc536dfda9ca246da9be6129fd53d4fcae92e1fcb"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/032.json",
    "sha256": "fc3fc478000a588ce071190a76fcd2df4ae74ae8a103f3d427e5b906aa431a80"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb-myt-prices-v1-25764-v2-batch-v1-1207-remove-25050-25052-25054-archive-shoehorns-1209-remove-chair-chair-sets-archive-11216-11491-14148-dimensions-20261214/details/033.json",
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
