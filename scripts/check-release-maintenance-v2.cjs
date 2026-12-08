'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),crypto=require('node:crypto');
const api=require('./release-maintenance-v2.cjs');
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
function testHarness(api,fs,path,hash,root){
  const assert=(ok,msg)=>{if(!ok)throw Error(msg)},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),out=[];
  const pass=(name,fn)=>{fn();out.push(name)};
  const reject=(fn,pattern)=>{try{fn()}catch(e){if(!String(e).includes(pattern))throw e;return}throw Error("Expected rejection: "+pattern)};
  const write=(r,p,s)=>{let f=path.join(r,p);fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,s)};
  const read=(r,p)=>fs.readFileSync(path.join(r,p)).toString("utf8"),load=(r,p)=>JSON.parse(read(r,p));
  const clone=x=>JSON.parse(JSON.stringify(x));
  const trees={};
  function fixture(site){
    const r=path.join(root,site),ep="baseline-"+site,base="data/releases/"+ep+"/",shell="shell-"+site;
    const products=[],docs={},assignments={};
    for(let i=1;i<=2;i++){
      const sid=1000+i,shard="details/00"+i+".json",pic="assets/products/"+sid+"/01.webp",id="model-"+sid;
      const price=site==="tetopt"?{wholesalePrice:7000+i,retailPrice:15000+i}:{retailPrice:14000+i*100,designerPrice:(14000+i*100)*85/100,designerDiscountPercent:15};
      const v={sourceId:sid,article:String(2000+i),specs:"Материал "+i,label:"Каталог "+i,primaryImage:pic,isNew:false,availability:"",mediaRevision:"rev-"+i,...price};
      const p={id,name:"Модель "+i,category:"Столы",collection:"",variantCount:1,detailShard:shard,detailMediaRevision:"shard-"+i,variants:[v]};products.push(p);
      const full=clone(p);full.variants[0].label="Карточка "+i;full.variants[0].images=[pic];docs[shard]={schemaVersion:1,products:{[id]:full},mediaRevision:"shard-"+i};assignments[String(sid)]=["14"];write(r,pic,"fixture-image-"+i)
    }
    const idx={schemaVersion:1,stats:{models:2,variants:2},products};
    write(r,base+"catalog-index.json",JSON.stringify(idx,null,2)+"\n");
    write(r,base+"category-assignments.json",JSON.stringify({schemaVersion:1,categoryLabels:{"14":"Столы"},assignments})+"\n");
    write(r,base+"catalog-routing.json",JSON.stringify({schemaVersion:1,aliases:{},movedLinks:{}})+"\n");
    for(const [p,d] of Object.entries(docs))write(r,base+p,JSON.stringify(d,null,2)+"\n");
    write(r,"index.html",'<script src="app.js?v='+shell+'"></script>');
    write(r,"app.js","const DATA_BASE='./"+base+"';");
    write(r,"variants.js","const paired=true;");
    const paths=["index.html?release="+shell,"app.js?v="+shell,"variants.js?v="+shell,base+"catalog-index.json",base+"category-assignments.json",base+"catalog-routing.json",...Object.keys(docs).map(p=>base+p)];
    const resources=paths.map(url=>({url,sha256:hash(read(r,url.split("?")[0]))}));
    write(r,"sw.js","const SHELL_VERSION="+JSON.stringify(shell)+";\nconst RESOURCES="+JSON.stringify(resources)+";\nconst DATA_PATH=new URL('data/releases/', 'https://example.test/');\n// Release checksum mismatch\n");
    write(r,"data/current-public-release.json",JSON.stringify({epoch:ep,counts:{models:2,variants:2,visibleMedia:2}})+"\n");
    trees[site]={r,base,paths,idx,docs};return r
  }
  const t=fixture("tetopt"),f=fixture("forma");
  const snapshots=()=>[api.readSnapshot(t,"tetopt",true),api.readSnapshot(f,"forma",true)];
  let [a,b]=snapshots();
  pass("Read both versioned snapshots, verify hashes/media and compare",()=>{const c=api.compare(a,b);assert(c.models===2&&c.variants===2&&c.photos===2&&c.mediaBytesCompared&&c.retailDifferences.length===2,"bad comparison")});
  const originals=[read(t,trees.tetopt.base+"catalog-index.json"),read(f,trees.forma.base+"catalog-index.json"),read(t,"sw.js"),read(f,"sw.js")];
  const edit={sourceId:1001,article:"2001",common:{specs:"Новые размеры",label:{index:"Новые размеры",detail:"Новые размеры"}},expected:{tetopt:{specs:"Материал 1",label:{index:"Каталог 1",detail:"Карточка 1"},wholesalePrice:7001,retailPrice:15001},forma:{specs:"Материал 1",label:{index:"Каталог 1",detail:"Карточка 1"},retailPrice:14100,designerPrice:11985,designerDiscountPercent:15}},prices:{tetopt:{wholesalePrice:10000,retailPrice:22000},forma:{retailPrice:22000,designerPrice:18700,designerDiscountPercent:15}}};
  pass("Reject stale article, old price, missing labels and invalid designer formula",()=>{
    let x=clone(edit);x.article="999";reject(()=>api.changeExisting(a,"tetopt",x),"Unknown/mismatched identity");
    x=clone(edit);x.expected.tetopt.wholesalePrice=1;reject(()=>api.changeExisting(a,"tetopt",x),"Stale expected price");
    x=clone(edit);delete x.common.label;reject(()=>api.changeExisting(a,"tetopt",x),"Explicit index/detail labels");
    x=clone(edit);x.prices.forma.designerPrice=10000;reject(()=>api.changeExisting(b,"forma",x),"Designer price must be exact");
  });
  pass("Apply explicit approved edit separately to each site",()=>{
    api.changeExisting(a,"tetopt",edit);api.changeExisting(b,"forma",edit);api.compare(a,b);
    assert(a.shape.variants.get("1001").v.wholesalePrice===10000&&b.shape.variants.get("1001").v.designerPrice===18700,"wrong prices");
    assert(!Object.hasOwn(b.shape.variants.get("1001").v,"wholesalePrice")&&!Object.hasOwn(a.shape.variants.get("1001").v,"designerPrice"),"price leak");
    assert(a.shape.variants.get("1001").v.label==="Новые размеры","label mismatch");
  });
  const ct=path.join(root,"out-t"),cf=path.join(root,"out-f");
  pass("Build isolated candidates and preserve unchanged shard bytes",()=>{
    api.candidate(a,ct,"test-release","test-release");api.candidate(b,cf,"test-release","test-release");
    for(const [site,r,o] of [["tetopt",t,ct],["forma",f,cf]]){
      const base="data/releases/test-release-"+site+"/";
      assert(read(r,trees[site].base+"details/002.json")===read(o,base+"details/002.json"),"unchanged shard rewritten");
      const marker=load(o,"data/current-public-release.json"),index=load(o,base+"catalog-index.json");
      assert(marker.epoch==="test-release-"+site&&index.stats.models===2&&index.products[1].variants[0].specs==="Материал 2","candidate data mismatch");
      const worker=api.workerParts(read(o,"sw.js"));
      for(const row of worker.resources){const p=row.url.split("?")[0],source=fs.existsSync(path.join(o,p))?o:r;assert(hash(read(source,p))===row.sha256,"candidate hash "+p)}
      assert(read(o,"app.js").includes("./"+base)&&!read(o,"app.js").includes(trees[site].base),"old base remains")
    }
    assert(eq(originals,[read(t,trees.tetopt.base+"catalog-index.json"),read(f,trees.forma.base+"catalog-index.json"),read(t,"sw.js"),read(f,"sw.js")]),"source mutated")
  });
  pass("Reject tampered JSON, missing media and unequal photo bytes",()=>{
    const p=trees.tetopt.base+"catalog-index.json",original=read(t,p);write(t,p,original+" ");reject(()=>api.readSnapshot(t,"tetopt"),"Manifest checksum mismatch");write(t,p,original);
    const pic="assets/products/1001/01.webp",orig=read(f,pic);write(f,pic,"different bytes");let [aa,bb]=snapshots();reject(()=>api.compare(aa,bb),"Different media bytes");write(f,pic,orig);
    assert(api.compare(...snapshots()).photos===2,"fixture restoration failed")
  });
  return out
}
const root=fs.mkdtempSync(path.join(os.tmpdir(),'release-maintenance-v2-'));
try{for(const t of testHarness(api,fs,path,hash,root))console.log('PASS '+t)}finally{fs.rmSync(root,{recursive:true,force:true})}
