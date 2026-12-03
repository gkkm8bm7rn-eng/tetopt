#!/usr/bin/env python3
"""Compare approvals with a named Git commit. Reject silent edits to the review ledger."""
import argparse
import subprocess
from catalog_policy import ROOT, POLICY, AUDIT, load, revision
from catalog_articles import read_bindings, article_only_change
import json


def verify(base):
    old_file = AUDIT.relative_to(ROOT).as_posix()
    subprocess.run(['git','rev-parse','--verify',base+'^{commit}'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    listing = subprocess.check_output(['git','ls-tree',base,'--',old_file],cwd=ROOT)
    if not listing:
        print('First review ledger on this base; complete inventory gate applies.')
        return
    old = json.loads(subprocess.check_output(['git','show',base+':'+old_file],cwd=ROOT))
    rules = load(POLICY)
    retired = set(map(str,rules['retiredDuplicates']+rules['removedSourceIds']))
    before = {r['sourceId']:r for r in old['rows']}
    after = {r['sourceId']:r for r in load(AUDIT)['rows']}
    if set(before)-set(after)-retired:
        raise ValueError('Previously reviewed records removed without a retirement decision')
    bindings = read_bindings()
    for sid,r in after.items():
        prev=before.get(sid,{})
        changed=any(prev.get(k)!=r.get(k) for k in ('decision','galleryReview','galleryPaths','galleryBlobs','productId','article','specs','name'))
        if prev.get('identitySha256') and prev['identitySha256']!=r.get('identitySha256'):
            changed=True
        if not changed:
            if set(prev.get('rejectedBlobs',[]))-set(r.get('rejectedBlobs',[])):
                raise ValueError('Rejected hashes disappeared: '+sid)
            continue
        if article_only_change(prev,r,bindings.get(sid)):
            continue
        if r.get('manualReview',{}).get('reason') and not r['galleryPaths']:
            continue
        history=r.get('reviewHistory',[])
        added=history[len(prev.get('reviewHistory',[])):]
        if not added or history[:len(prev.get('reviewHistory',[]))]!=prev.get('reviewHistory',[]):
            raise ValueError('Changed approval has no new visual decision: '+sid)
        proof=added[-1]
        previous_revision=revision([item for pair in zip(prev.get('galleryPaths',[]),prev.get('galleryBlobs',[])) for item in pair]) if prev else None
        if (added[0].get('expectedRevision')!=previous_revision or proof.get('expectedIdentity')!=r.get('identitySha256')
            or [(f['path'],f['gitBlobSha']) for f in proof.get('frames',[])]!=list(zip(r['galleryPaths'],r['galleryBlobs']))
            or not all(proof.get(k) for k in ('reviewer','evidence','reason'))):
            raise ValueError('Visual decision does not describe this change: '+sid)
        restored=set(prev.get('rejectedBlobs',[]))-set(r.get('rejectedBlobs',[]))
        authorized={b for h in added if h.get('ownerDecision') for b in h.get('restoreRejected',[])}
        if not restored<=authorized:
            raise ValueError('Previously rejected photo reinstated without consent: '+sid)
    print('Approval history verified against '+base)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base')
    verify(parser.parse_args().base)
