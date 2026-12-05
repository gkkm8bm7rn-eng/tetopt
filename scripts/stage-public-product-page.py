#!/usr/bin/env python3
"""Stage public product-page image candidates for private review.
Never infer article identity from URLs, publish images or bypass access controls.
"""
import json, hashlib, re
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,urljoin,urlunsplit
from urllib.request import build_opener,HTTPRedirectHandler,Request

PAGE_HOSTS={"secretdemaison.ru","www.secretdemaison.ru","avito.ru","www.avito.ru"}
IMAGE_SUFFIXES=("secretdemaison.ru","avito.st","avitocdn.ru","avito.ru","tetchair.ru")
def allowed(url,image=False):
    p=urlsplit(url)
    h=p.hostname or ""
    if p.scheme!="https" or p.username or p.password or p.port not in (443,None) or p.fragment:raise ValueError("Unsafe URL")
    if image:
        if not any(h==x or h.endswith("."+x) for x in IMAGE_SUFFIXES):raise ValueError("Unknown image host")
    elif h not in PAGE_HOSTS or (h.endswith("secretdemaison.ru") and not p.path.startswith("/products/")):
        raise ValueError("Unknown product page")
    return url
class SameHostRedirect(HTTPRedirectHandler):
    def __init__(self,image):self.image=image
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        allowed(newurl,self.image)
        if urlsplit(newurl).hostname!=urlsplit(req.full_url).hostname:raise ValueError("Cross-host redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(url,limit,image=False):
    allowed(url,image)
    req=Request(url,headers={"User-Agent":"Catalog media review/1.0"})
    with build_opener(SameHostRedirect(image)).open(req,timeout=22) as r:
        allowed(r.geturl(),image)
        data=r.read(limit+1)
        if len(data)>limit:raise ValueError("Response exceeds limit")
        return data,r.geturl(),r.headers.get("Content-Type","")
class ProductParser(HTMLParser):
    def __init__(self):
        super().__init__();self.meta={};self.ld=[];self.in_ld=False;self.buf=[];self.title=[];self.in_title=False
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t=="meta" and a.get("content"):self.meta.setdefault(a.get("property") or a.get("name") or a.get("itemprop"),[]).append(a["content"])
        if t=="script" and a.get("type","").lower()=="application/ld+json":self.in_ld=True;self.buf=[]
        if t=="title":self.in_title=True
    def handle_data(self,d):
        if self.in_ld:self.buf.append(d)
        if self.in_title:self.title.append(d)
    def handle_endtag(self,t):
        if t=="script" and self.in_ld:
            self.in_ld=False
            try:self.ld.append(json.loads("".join(self.buf)))
            except ValueError:pass
        if t=="title":self.in_title=False
def products(v):
    if isinstance(v,dict):
        typ=v.get("@type",[])
        if "Product" in ([typ] if isinstance(typ,str) else typ):yield v
        for key in ("@graph","mainEntity","itemListElement"):
            if key in v:yield from products(v[key])
    elif isinstance(v,list):
        for x in v:yield from products(x)
def image_urls(v):
    if isinstance(v,str):yield v
    elif isinstance(v,list):
        for x in v:yield from image_urls(x)
    elif isinstance(v,dict):
        for k in ("contentUrl","url"):
            if k in v:yield from image_urls(v[k])
def stage_page(article,url,out):
    out.mkdir(parents=True,exist_ok=False)
    report={"article":article,"source":url,"status":"manual-review-required","images":[],"identityEvidence":[]}
    try:
        # Tracking parameters are not required to identify the public listing.
        p=urlsplit(allowed(url));url=urlunsplit((p.scheme,p.netloc,p.path,"",""))
        body,final,typ=fetch(url,4*1024*1024)
        if "html" not in typ.lower():raise ValueError("Expected public HTML")
        (out/"page.html").write_bytes(body)
        parser=ProductParser();parser.feed(body.decode("utf-8",errors="replace"))
        pp=list(products(parser.ld));exact=[v for v in pp if str(v.get("sku","")).strip()==article]
        report.update(finalUrl=final,title="".join(parser.title),productMetadata=[{k:v.get(k) for k in ("name","sku","mpn","description") if k in v} for v in pp])
        if exact:report["identityEvidence"].append("Exact structured SKU")
        # No exact SKU: only single-product metadata/OG candidates, not a random product list.
        selected=exact if exact else pp if len(pp)==1 else []
        urls=[]
        for v in selected:urls.extend(image_urls(v.get("image",[])))
        urls+=parser.meta.get("og:image",[])+parser.meta.get("og:image:secure_url",[])
        seen=set()
        for u in list(dict.fromkeys(urls))[:12]:
            try:
                u=urljoin(final,u);data,origin,mime=fetch(u,24*1024*1024,True)
                ext="jpg" if data.startswith(b"\xff\xd8\xff") else "png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "webp" if data.startswith(b"RIFF") and data[8:12]==b"WEBP" else None
                if not ext:raise ValueError("Unsupported image signature")
                sha=hashlib.sha256(data).hexdigest()
                if sha in seen:continue
                seen.add(sha);name=sha+"."+ext;(out/name).write_bytes(data)
                report["images"].append({"file":name,"sha256":sha,"source":origin})
            except Exception as e:report.setdefault("imageErrors",[]).append(str(e)[:200])
        if report["images"]:report["status"]="staged-awaiting-exact-identity-and-visual-review"
    except Exception as e:report["error"]=str(e)[:250]
    (out/"review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report
if __name__=="__main__":
    p=ProductParser();p.feed('<script type="application/ld+json">{"@type":"Product","sku":"123","image":["https://secretdemaison.ru/a.jpg"]}</script>')
    assert list(products(p.ld))[0]["sku"]=="123"
    for u in ["http://secretdemaison.ru/products/a","https://secretdemaison.ru.evil.test/products/a","https://user@secretdemaison.ru/products/a"]:
        try:allowed(u)
        except ValueError:continue
        raise AssertionError("URL guard")
    print("PASS: structured metadata and restricted hosts")
