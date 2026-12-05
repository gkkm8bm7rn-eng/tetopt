#!/usr/bin/env python3
"""Stage exact-article supplier media for human/AI visual review, never publish.
The downloader uses only the known supplier endpoints, not arbitrary workbook
links. It never writes to the site, assigns a gallery or certifies a photo.
"""
import argparse
import base64
import hashlib
from html import escape
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
from urllib.error import URLError
from urllib.parse import urlsplit, parse_qs, urljoin
from urllib.request import build_opener, HTTPRedirectHandler, Request
import zipfile
from catalog_policy import ROOT

HOSTS={"tetchair.ru","www.tetchair.ru","price.tetchair.ru"}
MAX_ARCHIVE=128*1024*1024
MAX_HTML=2*1024*1024
MAX_IMAGE=24*1024*1024
MAX_EXPANDED=256*1024*1024
MAX_ENTRIES=250
EXTS={".jpg":"jpg",".jpeg":"jpg",".png":"png",".webp":"webp",".avif":"avif"}

def checked_article(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{1,12}",value) or not int(value):
        raise ValueError("Explicit positive supplier article required")
    return value

def urls(article):
    a=checked_article(article)
    return {"archive":"https://price.tetchair.ru/download_photo/?id="+a,
            "photoPage":"https://tetchair.ru/about/foto/?catalog_id=&good_id="+a+"&page=1"}

def verified_url(url, article, kind):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname not in HOSTS or p.username or p.password or p.port not in (None,443) or p.fragment:
        raise ValueError("Unapproved photo source")
    q=parse_qs(p.query,keep_blank_values=True)
    if kind=="archive":
        if p.path.rstrip("/")!="/download_photo" or set(q)!={"id"} or q["id"]!=[article]:
            raise ValueError("Archive source is not tied to exact article")
    elif kind=="photoPage":
        if p.path.rstrip("/")!="/about/foto" or q.get("good_id")!=[article] or set(q)-{"good_id","catalog_id","page"}:
            raise ValueError("Photobank source is not tied to exact article")
    else:
        raise ValueError("Unknown source type")
    return url

class ExactRedirect(HTTPRedirectHandler):
    def __init__(self,article,kind):
        self.article,self.kind=article,kind
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        verified_url(newurl,self.article,self.kind)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url,article,kind,limit):
    verified_url(url,article,kind)
    opener=build_opener(ExactRedirect(article,kind))
    req=Request(url,headers={"User-Agent":"FORMA-HOME catalog media review/1.0"})
    with opener.open(req,timeout=25) as response:
        verified_url(response.geturl(),article,kind)
        data=response.read(limit+1)
        if len(data)>limit:
            raise ValueError("Supplier response exceeds review limit")
        return data

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href")
            if href:
                self.links.append(href)

def page_archives(body,page_url,article):
    parser=Links()
    parser.feed(body.decode("utf-8",errors="replace"))
    result=[]
    for href in parser.links:
        url=urljoin(page_url,href)
        try:
            verified_url(url,article,"archive")
        except ValueError:
            continue
        if url not in result:
            result.append(url)
    return result

def image_signature(data,ext):
    if ext=="jpg":
        return data.startswith(b"\xff\xd8\xff")
    if ext=="png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext=="webp":
        return len(data)>=12 and data[:4]==b"RIFF" and data[8:12]==b"WEBP"
    if ext=="avif":
        return len(data)>=16 and data[4:8]==b"ftyp" and data[8:12] in (b"avif",b"avis")
    return False

def extract(data,folder):
    if len(data)>MAX_ARCHIVE or not zipfile.is_zipfile(io.BytesIO(data)):
        raise ValueError("Supplier response is not a supported ZIP archive")
    rows,seen=[],set()
    total=0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist()
        if len(entries)>MAX_ENTRIES:
            raise ValueError("Too many archive entries")
        for entry in entries:
            p=PurePosixPath(entry.filename)
            if (p.is_absolute() or ".." in p.parts or "\\" in entry.filename
                or re.match(r"^[A-Za-z]:",entry.filename) or stat.S_ISLNK(entry.external_attr>>16)):
                raise ValueError("Unsafe archive entry")
            if entry.is_dir():
                continue
            ext=EXTS.get(p.suffix.casefold())
            if not ext:
                continue
            if entry.flag_bits&1 or entry.file_size>MAX_IMAGE:
                raise ValueError("Encrypted or oversized image")
            total+=entry.file_size
            if total>MAX_EXPANDED:
                raise ValueError("Expanded images exceed limit")
            with z.open(entry) as src:
                image=src.read(MAX_IMAGE+1)
            if len(image)!=entry.file_size or not image_signature(image,ext):
                raise ValueError("Invalid image signature or size")
            sha=hashlib.sha256(image).hexdigest()
            if sha in seen:
                continue
            seen.add(sha)
            name="image-"+sha+"."+ext
            (folder/name).write_bytes(image)
            rows.append({"file":"images/"+name,"sha256":sha,"originalArchiveName":entry.filename,
                         "bytes":len(image),"visualApproval":False})
    if not rows:
        raise ValueError("No supported images in supplier archive")
    return rows

def stage(article,output,local_archive=None,fetcher=fetch):
    article=checked_article(article)
    out=output.resolve()
    if out==ROOT or ROOT in out.parents or out.exists():
        raise ValueError("Choose new private review directory outside repository")
    os.umask(0o077)
    sources=urls(article)
    attempts=[]
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="supplier-review-",dir=out.parent) as tmp:
        package=Path(tmp)/"review"
        package.mkdir()
        images=package/"images"
        images.mkdir()
        result={"schemaVersion":1,"article":article,"sources":sources,
                "status":"manual-review-required","visualApproval":False,
                "attempts":attempts,"images":[],"archiveSha256":None}
        def attempt(url,data):
            try:
                rows=extract(data,images)
            except (ValueError,RuntimeError,zipfile.BadZipFile,OSError) as exc:
                # A partially extracted archive is not an approved source.
                for p in images.iterdir():
                    p.unlink()
                attempts.append({"source":url,"status":"rejected","reason":str(exc)[:300]})
                return False
            attempts.append({"source":url,"status":"staged"})
            result.update(status="staged-awaiting-visual-review",images=rows,
                          archiveSha256=hashlib.sha256(data).hexdigest())
            return True
        def remote(url,kind,limit):
            try:
                return fetcher(url,article,kind,limit)
            except (URLError,ValueError,OSError) as exc:
                attempts.append({"source":url,"status":"unavailable","reason":str(exc)[:300]})
                return None
        if local_archive:
            with local_archive.open("rb") as f:
                data=f.read(MAX_ARCHIVE+1)
            attempt("provided-local-archive-unverified-origin",data)
        else:
            data=remote(sources["archive"],"archive",MAX_ARCHIVE)
            if data is None or not attempt(sources["archive"],data):
                # Search the exact product photobank page, never a similar item.
                page=remote(sources["photoPage"],"photoPage",MAX_HTML)
                if page is not None:
                    found=page_archives(page,sources["photoPage"],article)
                    attempts.append({"source":sources["photoPage"],"status":"searched",
                                     "exactArticleArchiveLinks":len(found)})
                    for link in found[:3]:
                        data=remote(link,"archive",MAX_ARCHIVE)
                        if data is not None and attempt(link,data):
                            break
        result["requiredReview"]=["confirm source and exact article",
            "match all frames to material, colour, dimensions, construction and packaging",
            "select whole assembled normal-position cover, preferably three-quarter",
            "if no acceptable whole view, repeat photobank search then manual selection",
            "choose meaningful gallery length by product complexity",
            "approve grouping, category and gallery using existing reviewed intake"]
        (package/"review.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        figures="".join('<figure><img src="'+escape(v["file"],quote=True)+'" loading="lazy"><figcaption>'+
            escape(v["originalArchiveName"])+"</figcaption></figure>" for v in result["images"])
        (package/"review.html").write_text('<!doctype html><meta charset="utf-8"><title>Supplier review</title>'
            '<style>body{font:16px sans-serif}main{display:flex;flex-wrap:wrap}figure{width:240px}img{width:240px;height:200px;object-fit:contain}</style>'
            '<h1>Article '+escape(article)+'</h1><p>Unverified visual candidates — no publication.</p><main>'+figures+'</main>',encoding="utf-8")
        if out.exists():
            raise ValueError("Destination exists")
        package.rename(out)
    return result

def self_test():
    png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aK9sAAAAASUVORK5CYII=")
    def archive(entries):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            for name,data in entries:
                z.writestr(name,data)
        return b.getvalue()
    data=archive([("front.png",png),("copy.png",png),("info.txt",b"info")])
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        local=p/"sample.zip"
        local.write_bytes(data)
        r=stage("123",p/"local",local)
        assert r["status"]=="staged-awaiting-visual-review" and len(r["images"])==1 and not r["visualApproval"]
        bad=p/"bad.zip"
        bad.write_bytes(archive([("../outside.png",png)]))
        r=stage("123",p/"unsafe",bad)
        assert r["status"]=="manual-review-required" and not r["images"]
        calls=[]
        def fallback(url,a,kind,limit):
            calls.append(kind)
            if len(calls)==1:
                raise URLError("unavailable")
            if kind=="photoPage":
                return b'<a href="https://price.tetchair.ru/download_photo/?id=123">archive</a><a href="https://price.tetchair.ru/download_photo/?id=999">wrong</a>'
            return data
        r=stage("123",p/"fallback",fetcher=fallback)
        assert calls==["archive","photoPage","archive"] and len(r["images"])==1
        def unavailable(*args):
            raise URLError("unavailable")
        r=stage("123",p/"missing",fetcher=unavailable)
        assert not r["images"] and r["status"]=="manual-review-required"
    assert not page_archives(b'<a href="https://evil.example/download_photo/?id=123">bad</a>',urls("123")["photoPage"],"123")
    print("PASS: safe ZIP staging, deduplication, exact-article second search, unsafe/missing source hold")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--article")
    parser.add_argument("--output",type=Path)
    parser.add_argument("--local-archive",type=Path,help="Local supplier archive; origin remains unverified")
    parser.add_argument("--self-test",action="store_true")
    args=parser.parse_args()
    if args.self_test:
        self_test()
        if not args.article:
            return
    if not args.article or not args.output:
        parser.error("Provide exact supplier --article and private --output")
    result=stage(args.article,args.output,args.local_archive)
    print(json.dumps({"article":result["article"],"status":result["status"],"images":len(result["images"])}))

if __name__=="__main__":
    main()
