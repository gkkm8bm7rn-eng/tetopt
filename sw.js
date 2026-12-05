/* One immutable catalog snapshot and matching shell. Never mix revisions. */
const SHELL_VERSION="20261205-common-0778c05694ad1287";
const RESOURCES=[
  {
    "url": "index.html?release=20261205-common-0778c05694ad1287",
    "key": "index.html",
    "sha256": "7eb41009940703fd18348de40111c96c8be807613eaf040f814c3f1e512f9029"
  },
  {
    "url": "storefront.css?v=20261205-common-0778c05694ad1287",
    "sha256": "d8d1573d04cea047fe10f42c97224bb688c3ec561b16c7dbb580e58c57be158e"
  },
  {
    "url": "media-policy.js?v=20261205-common-0778c05694ad1287",
    "sha256": "2011a7c048ea170fb4820f27695d238911097e90188fefa5d85b290d64bc3d65"
  },
  {
    "url": "variants.js?v=20261205-common-0778c05694ad1287",
    "sha256": "6406e9a0ea56b37a05f5290a6cb04c949a872fb520ca4adca32250f19c953279"
  },
  {
    "url": "app.js?v=20261205-common-0778c05694ad1287",
    "sha256": "0150d2eb470fa2a4d75ac2e6c18aa8a8c7ca9b7d8b1adbb4d9a36b1bc4aaabe5"
  },
  {
    "url": "search-fallback.js?v=20261205-common-0778c05694ad1287",
    "sha256": "4cc7168e260f63ebe0ecfa67ac2c16016bbb8049bb3c19d8d44b6db8a73f236e"
  },
  {
    "url": "cart-feedback.js?v=20261205-common-0778c05694ad1287",
    "sha256": "a32a6186b0708cfdcff6cf7028ea50e41df9148c36e7753fc308a5cf10a5fd28"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/catalog-index.json",
    "sha256": "a629e3530e0a59a1141fc0b4a3dad8f5b8fb7c8997a497d569bd678c67868c92"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/catalog-routing.json",
    "sha256": "fee78d11890615dd0d0af3e3573421322e3c86050869e80da5cc3972c1f7ba53"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/category-assignments.json",
    "sha256": "659a95f210ab8b1bffe10f70e30cf260cbcdf0a3361ca4bf567f02dc21b524f6"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/001.json",
    "sha256": "0845847f1df0ea1ffcebaa3bb64d76dfe04a45d392ee2d7aa5d4d61f0441e82f"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/002.json",
    "sha256": "218108a2188de9f8618b9c3e9d027bba072f7f8d26e835b21063215846783d90"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/003.json",
    "sha256": "aa541e308472a901dac7adcc7e6e70a0aeb99b10c5a33940154e8a22a9c43a3e"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/004.json",
    "sha256": "1fb4c5852ed74acec2b0cf59046ec6eaef1e2e3645c6b27bec9a44f0f41731d0"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/005.json",
    "sha256": "7468f6357510dcbe18276968948ef8d085e885b768a895229be023e99f582f38"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/006.json",
    "sha256": "0ff61644611fa56bc27098d05ac69a73ab7ed372e756cfaf668b591813c19de4"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/007.json",
    "sha256": "edf1c9f66fe5b80a8d45f865b2952aeaccffcf70567730d9c5edde9353005c44"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/008.json",
    "sha256": "dca21462400b611d9076557d40153892f4bdc310ae224baade014ad6b76a7fd5"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/009.json",
    "sha256": "7c0c64ca36e8bac1a8e5eb7dd5783e6077842e3c914a4af83232c3fee346bf7b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/010.json",
    "sha256": "3a3194b59e1350d604bb4dbcf83fc8a6cbc07fd3b4e0be96352e99fdc3420f8b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/011.json",
    "sha256": "4fa49020e128049787fb53a05d7f4ead06098e774a4e5412c15aacde6b402b91"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/012.json",
    "sha256": "d8fe74a1ae9fe9dfec3afe99ae5bc82560fe409cf8f9833407c10f2f328183df"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/013.json",
    "sha256": "84b4afdf7bccda1dcf525c5bd0400e81b8fd2fbad66a2e339aa3e6a05315a1c5"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/014.json",
    "sha256": "987454621ecbea647607da673c909012cb189bfa3a9b02dd952509563ae46340"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/015.json",
    "sha256": "5bba2725b3bd809bf88ab340d37f4d61c9ed2460409f7b145942ed68af4ed11b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/016.json",
    "sha256": "1f106dec24c3e474bd553612f825ed641b89ade3646fb5d7a112eeda8ed133a1"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/017.json",
    "sha256": "c2e079efee3a4e46a6f5f4b6e23fcd5413426196730a2f64329cea0b7c2f3193"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/018.json",
    "sha256": "d9151e100898a5758a1adf69a5e3c14fa73529854bbc1cfbabb3d590c9867585"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/019.json",
    "sha256": "e91f63bc6ced0441bff14f53f929276707195e1754da27bc9dc11e70550c83fa"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/020.json",
    "sha256": "074b74e7029993035d20ba67f9658271473f7d2a7f2078fbed7a5a1732ee658b"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/021.json",
    "sha256": "eaab7a35d5078dcc79cd0c547da426d8ffbe4d6c8a086f4ee4f11af0d5a6cdc8"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/022.json",
    "sha256": "bfc8814545518ba877907fed4789abc6f99d72b78a51572666ac7d5832777612"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/023.json",
    "sha256": "e0ca85b3b2de1fcaa716ed9e625f484b5ec669e5e353cb76583c3c6da8e496df"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/024.json",
    "sha256": "dd1105532da36b426520e2cbfb427023f6ba69f46173ad3ccc47ad449d020630"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/025.json",
    "sha256": "f8b6e227e6b9a2bd28fe5e44c52a7c59f85df7804eea2965005788c9b5fc19dd"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/026.json",
    "sha256": "dc2e39c643e592c43babceaba38779be0b8bad37b7ed93c4a29576ee3f249e69"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/027.json",
    "sha256": "48aa43388d7ee8e9b0271821e27585487b92f9fab045b2e8e471d8a20a8869f7"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/028.json",
    "sha256": "abb86c775fb3f6aa8e9bd707965a2ec4aa84f9d6c7e165f642f12c89b766d3b0"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/029.json",
    "sha256": "5767c54fe0202c421683df68cfd4a9aa9b9d861e1f8a0bdcd39fcd5fd087ff2d"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/030.json",
    "sha256": "2fe59ed046c9e8b4cf33bd753b268dbdb1b3526e010a98d1d3b29176bf5247ca"
  },
  {
    "url": "data/releases/20261205-97b87afe8996c0bb/details/031.json",
    "sha256": "5099fe5dbc349b87c02896e92511573210f3b069b3bca291487d4dabf6b458c9"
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
