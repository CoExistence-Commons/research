"""Stage 4.8.4.6 acceptance scenarios; generated fictional data only."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from storage_paths import entity_path, bucket, LAYOUT
from id_allocator import empty_ledger, plan_allocations, plan_retirement
from load_canonical import load, verify_history, LoadError
from validate_bundle import validate

LEDGER=LAYOUT['reserved_allocator_path']
FIX=json.loads((ROOT/'tests/fixtures/valid-bundle.json').read_text())
templates={x['type']:x for x in FIX['entities']}
passed=0

def check(condition,message):
    if not condition:raise AssertionError(message)

def save(root,name,obj):
    path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def read(root,name):return json.loads((root/name).read_text(encoding='utf-8'))

def all_hashes(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

def item(kind,n,parent=None,order=1):
    r=deepcopy(templates[kind])
    prefix=LAYOUT['entity_prefixes'][kind]
    ident=f'COEX-{prefix}{n:04d}'
    r.update(id=ident,title=f'Fictional acceptance fixture {kind} {n}',
             order=order,provenance=[{'kind':'synthetic','locator':f'acceptance-fixture:{ident}'}])
    for k in ['content_path','legacy_refs','public_path']:r.pop(k,None)
    if parent:r['parent_id']=parent
    if kind=='research_question':
        r.update(lifecycle='planned',publication_state='approved',discussion=None,synthesis_status='none',
                 public_path=f'/research/{ident}/',
                 legacy_refs=[{'system':'historic_number','kind':'display_number','value':f'fictional-q-{n}'}])
    return r

def construct(root,records):
    root.mkdir()
    save(root,'fixture-only.json',{'fixture_only':True})
    plan=plan_allocations(empty_ledger(),[{'kind':r['type'],'origin':{k:r['provenance'][0][k] for k in ('kind','locator')}} for r in records])
    check(plan['assigned_ids']==[r['id'] for r in records],'Fixture ledger and paths disagree')
    save(root,LEDGER,plan['candidate'])
    for r in records:save(root,entity_path(r['type'],r['id']),r)

def outcome(name,fn,code=None):
    global passed
    try:fn()
    except LoadError as err:
        check(err.code==code,f'{name}: expected {code}, got {err}')
    else:
        check(code is None,f'{name}: accepted invalid candidate')
    passed+=1
    print('PASS | '+name,flush=True)

with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    records=[item('collection',1)]
    for n in range(1,18):records.append(item('section',n,'COEX-P0001',n))
    topic_count=Counter()
    for n in range(1,326):
        sec=(n-1)%17+1
        topic_count[sec]+=1
        records.append(item('subtopic',n,f'COEX-S{sec:04d}',topic_count[sec]))
    question_count=Counter()
    for n in range(1,8579):
        topic=(n-1)%325+1
        question_count[topic]+=1
        records.append(item('research_question',n,f'COEX-T{topic:04d}',question_count[topic]))
    large=tmp/'inventory-scale'
    construct(large,records)
    prior=all_hashes(large)
    clock=time.monotonic()
    snap=load(large)
    elapsed=time.monotonic()-clock
    def scale():
        counts=Counter(r['type'] for r in snap.bundle['entities'])
        check(counts=={'collection':1,'section':17,'subtopic':325,'research_question':8578},str(counts))
        q=[r for r in snap.bundle['entities'] if r['type']=='research_question']
        check(len({r['parent_id'] for r in q})==325,'Not all topics covered')
        check(len({bucket(r['id']) for r in q})==18,'Unexpected bucket count')
        check(len(snap.ledger['allocations'])==8921,'Unexpected allocation count')
        check(all_hashes(large)==prior,'Loader modified input')
    outcome('Full-scale synthetic hierarchy: 8,921 records; 8,578 questions; 18 question buckets; all source bytes unchanged',scale)
    print(f'METRIC | inventory-scale load: {elapsed:.2f} s; {len(prior)} input files',flush=True)
    def release():
        errors=validate(snap.bundle,large,release=True)
        check('FIXTURE_RELEASE' in {x[0] for x in errors},'Synthetic release accepted')
    outcome('Inventory-scale fixture cannot pass release validation',release)
    # Corrupt one high-numbered record and validate the full inventory again.
    path=entity_path('research_question','COEX-Q8578')
    r=read(large,path);r['parent_id']='COEX-T9999';save(large,path,r)
    outcome('Inventory-scale corruption at final question rejected',lambda:load(large),'BAD_PARENT')
    shutil.rmtree(large)

    base=tmp/'base'
    construct(base,[item('collection',1),item('section',1,'COEX-P0001'),
                    item('subtopic',1,'COEX-S0001',1),item('subtopic',2,'COEX-S0001',2),
                    item('research_question',1,'COEX-T0001')])
    old=load(base);q=entity_path('research_question','COEX-Q0001')
    q2=entity_path('research_question','COEX-Q0002')
    previous_hashes=all_hashes(base)
    def transition(label,change,code=None,digest=None):
        dest=tmp/'candidate';shutil.copytree(base,dest)
        try:
            change(dest)
            outcome(label,lambda:verify_history(old,load(dest),old.digest if digest is None else digest),code)
        finally:shutil.rmtree(dest)
        check(all_hashes(base)==previous_hashes,'Base was modified')
    def reparent(dest):
        x=read(dest,q);x.update(parent_id='COEX-T0002',title='Fictional refined question')
        save(dest,q,x)
    transition('Reparenting preserves identity, route and historical references',reparent)
    def new(dest):
        rec=item('research_question',2,'COEX-T0001',2)
        p=plan_allocations(read(dest,LEDGER),[{'kind':rec['type'],'origin':{'kind':'synthetic','locator':rec['provenance'][0]['locator']}}])
        check(p['assigned_ids']==['COEX-Q0002'],'Wrong next identity')
        save(dest,LEDGER,p['candidate']);save(dest,q2,rec)
    transition('New synthetic record and candidate ledger accepted together',new)
    def retire(dest):
        x=read(dest,q);x['lifecycle']='retired';save(dest,q,x)
        save(dest,LEDGER,plan_retirement(read(dest,LEDGER),'COEX-Q0001'))
    transition('Retirement retains original allocation and record',retire)
    def drop(dest):
        (dest/q).unlink()
        ledger=read(dest,LEDGER);del ledger['allocations']['COEX-Q0001'];ledger['next_sequence']['Q']=1
        save(dest,LEDGER,ledger)
    transition('Coordinated record and ledger deletion rejected by trusted history',drop,'ALLOCATION_REMOVED')
    def reassign(dest):
        x=read(dest,q);x['provenance'][0]['locator']='acceptance-fixture:substituted';save(dest,q,x)
        ledger=read(dest,LEDGER);ledger['allocations']['COEX-Q0001']['origin']['locator']='acceptance-fixture:substituted';save(dest,LEDGER,ledger)
    transition('Coordinated ledger and provenance reassignment rejected',reassign,'ALLOCATION_REASSIGNED')
    def remove_legacy(dest):
        x=read(dest,q);x.pop('legacy_refs');save(dest,q,x)
    transition('Legacy reference deletion rejected by trusted history',remove_legacy,'LEGACY_REF_REMOVED')
    transition('Valid proposed addition rejected on stale base digest',new,'STALE_SNAPSHOT',digest='0'*64)

    def cli():
        args=[sys.executable,str(ROOT/'scripts/load_canonical.py'),str(base),'--trusted-base',str(base),'--base-digest',old.digest]
        run=subprocess.run(args,capture_output=True,text=True)
        check(run.returncode==0 and 'History: verified' in run.stdout,run.stdout+run.stderr)
    outcome('CLI verifies trusted base and exits successfully',cli)
    def cli_invalid():
        args=[sys.executable,str(ROOT/'scripts/load_canonical.py'),str(base),'--trusted-base',str(base),'--base-digest','0'*64]
        run=subprocess.run(args,capture_output=True,text=True)
        check(run.returncode!=0 and 'STALE_SNAPSHOT' in run.stdout,run.stdout+run.stderr)
    outcome('CLI exits nonzero on stale trusted snapshot',cli_invalid)
print(f'{passed}/{passed} additional acceptance scenarios passed.',flush=True)
