#!/usr/bin/env python3
"""Exercise the actual importer in a temporary checkout. Approved photo files are read-only inputs."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from catalog_policy import ROOT, AUDIT, load, save


def check(directory):
    for name in ('scripts','data','audits'):
        shutil.copytree(ROOT/name,directory/name,ignore=shutil.ignore_patterns('__pycache__'))
    for name in ('catalog.json','merchandising.json'):
        shutil.copy2(ROOT/name,directory/name)
    (directory/'assets').symlink_to(ROOT/'assets',target_is_directory=True)
    index_path=directory/'data/catalog-index.json'
    audit_path=directory/AUDIT.relative_to(ROOT)
    rules=load(directory/'data/catalog-policy.json')
    before=audit_path.read_bytes()
    index=load(index_path)
    index['products'].reverse()
    for model in index['products']:
        model['variants'].reverse()
    save(index_path,index)
    shards=sorted((directory/'data/details').glob('*.json'))
    for shard in shards:
        doc=load(shard)
        doc['products']=dict(reversed(doc['products'].items()))
        for model in doc['products'].values():
            model['variants'].reverse()
        save(shard,doc)
    model=next(m for m in index['products'] if m['detailShard']==shards[-1].relative_to(directory/'data').as_posix())
    v=model['variants'][0]
    retired=rules['retiredDuplicates'][0]
    new_id=max(v['sourceId'] for m in index['products'] for v in m['variants'])+1
    patches=[{'sourceId':v['sourceId'],'wholesalePrice':v['wholesalePrice']+1,'availability':'Контроль'},
             {'sourceId':294,'specs':'иная конструкция основания'},
             {'sourceId':new_id,'article':'TEST-NEW','modelId':'model-test'},
             {'sourceId':new_id+1,'article':rules['excludedArticles'][0]},
             {'sourceId':retired}]
    def invoke(script,*args,ok=True):
        result=subprocess.run([sys.executable,str(directory/'scripts'/script),*args],capture_output=True,text=True,cwd=directory)
        if (result.returncode==0)!=ok:
            raise RuntimeError(result.stdout+result.stderr)
    save(directory/'control.json',patches)
    invoke('update-catalog.py','control.json','--apply')
    invoke('update-catalog.py','control.json','--apply')
    assert before==audit_path.read_bytes()
    current=load(index_path)
    variants={v['sourceId']:v for m in current['products'] for v in m['variants']}
    assert variants[v['sourceId']]['wholesalePrice']==v['wholesalePrice']+1
    assert variants[v['sourceId']]['availability']=='Контроль'
    assert variants[294]['specs']!='иная конструкция основания'
    assert new_id not in variants and retired not in variants
    queue=load(directory/'audits/catalog-intake.json')
    assert queue[str(new_id)]['reason']==['new product'] and 'specs' in queue['294']['reason']
    assert str(new_id+1) not in queue
    save(directory/'control.json',[{'sourceId':294,'images':['unreviewed']}])
    invoke('update-catalog.py','control.json','--apply',ok=False)
    invoke('audit-catalog-media.py','--gate')
    print(f'PASS: {len(shards)} shards, reordering, price/availability, existing approvals, new and changed identities, exclusions, retry and rejected media write.')


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='tetopt-check-') as tmp:
        check(Path(tmp))
