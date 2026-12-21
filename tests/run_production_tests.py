"""Exercise production-format logic on disposable fictional Git histories.

The records deliberately simulate non-synthetic source provenance to exercise
real-format branches; all data, approvals, histories and ownership are fictional.
They are created only in a temporary private environment, never shipped.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from validate_production import validate_candidate, LoadError
from id_allocator import empty_ledger,plan_allocations
from storage_paths import entity_path,publication_paths,methodology_path,LAYOUT
from load_canonical import load
FIX=json.loads((ROOT/'tests/fixtures/valid-bundle.json').read_text())
T={x['type']:x for x in FIX['entities']}
LEDGER=LAYOUT['reserved_allocator_path']
OWNER='FICTIONAL test owner'
Q=entity_path('research_question','COEX-Q0001')
TOP=entity_path('subtopic','COEX-T0001')
PUB,BODY=publication_paths('COEX-T0001','content',1)
METHOD=methodology_path('0.11')
passed=0

def check(ok,msg):
    if not ok:raise AssertionError(msg)

def git(repo,*args):
    e=dict(os.environ,GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull)
    r=subprocess.run(['git','-C',str(repo),*args],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=e)
    return r.stdout.decode().strip()

def put(repo,path,obj):
    p=repo/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')

def patch(repo,path,fn):
    p=repo/path;v=json.loads(p.read_text());fn(v);put(repo,path,v)

def commit(repo):
    git(repo,'add','-A');git(repo,'commit','--allow-empty','-m','FICTIONAL private test commit')
    return git(repo,'rev-parse','HEAD')

def init(repo):
    repo.mkdir()
    git(repo,'init','-b','main')
    git(repo,'config','user.name','Fictional Test')
    git(repo,'config','user.email','fixture@example.invalid')
    git(repo,'config','commit.gpgsign','false')
    (repo/'README.md').write_text('FICTIONAL private validation fixture')
    (repo/'registry').mkdir();(repo/'registry/README.md').write_text('Reserved fictional data')
    b=commit(repo);git(repo,'checkout','-b','candidate');return b

def model():
    out=[]
    for kind,prefix,parent in [('collection','P',None),('section','S','COEX-P0001'),
                              ('subtopic','T','COEX-S0001'),('research_question','Q','COEX-T0001')]:
        r=deepcopy(T[kind]);i=f'COEX-{prefix}0001'
        # Simulated non-synthetic format only. Never actual provenance.
        r.update(id=i,title='FICTIONAL production-format test '+kind,order=1,
                 publication_state='approved',provenance=[{'kind':'editorial','locator':'FICTIONAL-TEST:'+i}])
        for field in ('content_path','legacy_refs','public_path'):r.pop(field,None)
        if parent:r['parent_id']=parent
        if kind=='research_question':
            r.update(lifecycle='planned',synthesis_status='none',discussion=None,
                     public_path=f'/research/{i}/',legacy_refs=[{'system':'historic_number','kind':'display_number','value':'FICTIONAL-Q1'}])
        out.append(r)
    return out

def proposed(repo,with_prose=True,with_method=True):
    records=model()
    plan=plan_allocations(empty_ledger(),[{'kind':r['type'],'origin':{'kind':'editorial','locator':r['provenance'][0]['locator']}} for r in records])
    put(repo,LEDGER,plan['candidate'])
    if with_prose:
        target=records[2];target['content_path']=BODY.as_posix()
        pub=deepcopy(FIX['publications'][0])
        pub.update(entity_id=target['id'],kind='content',body_path=BODY.as_posix(),
                   publication_state='approved',provenance=[{'kind':'editorial','locator':'FICTIONAL-TEST:content'}])
        pub.pop('published_at',None)
        put(repo,PUB,pub);(repo/BODY).write_text('FICTIONAL prose, no original research content.\n')
    for r in records:put(repo,entity_path(r['type'],r['id']),r)
    if with_method:
        m=deepcopy(FIX['methodologies'][0]);m.update(version='0.11',publication_state='approved')
        m.pop('published_at',None)
        def replace(r):
            if isinstance(r,dict):
                if r.get('kind')=='synthetic':r.update(kind='editorial',locator='FICTIONAL-TEST:methodology',note='Fictional format test, not CoEx methodology')
                for v in r.values():replace(v)
            if isinstance(r,list):
                for v in r:replace(v)
        replace(m)
        # Ensure a full 7/40/3 placeholder inventory for release-format test.
        for group,ids in [('lenses',[f'L{i:02d}' for i in range(1,8)]),('factors',[f'F{i}' for i in range(1,41)]),
                          ('principles',['AP-RCP','AP-DIF','AP-REV'])]:
            existing={x['id']:x for x in m[group]}
            template=m[group][0]
            m[group]=[deepcopy(existing.get(i,template)) for i in ids]
            for rec,i in zip(m[group],ids):rec['id']=i
        put(repo,METHOD,m)

def approve(path,b,c,fn=None):
    a={'schema_version':'1.0','base_commit':b,'candidate_commit':c,'approver':OWNER,
       'decision':'approved','scope':'public-repository-registration'}
    if fn:fn(a)
    put(path.parent,path.name,a)

def run(label,mutate=None,code=None,receipt=None,base_data=False,stale=False,additional_commit=False,inside=False):
    global passed
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);repo=tmp/'repo';b=init(repo)
        proposed(repo)
        if base_data:
            b=commit(repo);git(repo,'update-ref','refs/heads/main',b)
            # Create a valid new data change unless mutation deliberately replaces it.
            patch(repo,Q,lambda r:r.update(title='FICTIONAL revised question'))
        if mutate:mutate(repo)
        c=commit(repo)
        if additional_commit:c=commit(repo)
        if stale:git(repo,'update-ref','refs/heads/main',c)
        external=(repo if inside else tmp)/'approval.json'
        approve(external,b,c,receipt)
        ref_before=git(repo,'show-ref')
        try:
            result=validate_candidate(repo,b,c,external,OWNER)
        except LoadError as e:check(e.code==code,f'{label}: expected {code}; got {e}')
        else:
            check(code is None,f'{label}: accepted invalid candidate')
            check(result['records']['entities']==4,'Wrong loaded record count')
        check(git(repo,'show-ref')==ref_before,'Validator changed refs')
    passed+=1;print('PASS | '+label,flush=True)

if __name__ == "__main__":
    run('Initial approved registration with complete methodology and paired provenance/body')
    run('Approved existing title refinement with trusted history',base_data=True)
    run('Approval must bind exact candidate',code='APPROVAL_REVISION',receipt=lambda a:a.update(candidate_commit='0'*40))
    run('Approval must bind exact base',code='APPROVAL_REVISION',receipt=lambda a:a.update(base_commit='0'*40))
    run('Wrong approver denied',code='APPROVAL_OWNER',receipt=lambda a:a.update(approver='Fictional other owner'))
    run('Approval scope cannot authorize publication',code='APPROVAL_SCOPE',receipt=lambda a:a.update(scope='publication'))
    run('Approval supplied inside repository rejected',code='APPROVAL_LOCATION',inside=True)
    run('Stale main rejected',code='STALE_MAIN',stale=True)
    run('Intermediate history cannot conceal prior exposure',code='CANDIDATE_PARENT',additional_commit=True)
    run('Unrelated executable or workflow change rejected',lambda r:(r/'unexpected.py').write_text('raise AssertionError("must never execute")'),'PROTECTED_PATH')
    run('Fixture marker rejected',lambda r:put(r,'fixture-only.json',{'fixture_only':True}),'FIXTURE_RELEASE')
    run('Draft metadata rejected',lambda r:patch(r,Q,lambda x:x.update(publication_state='draft')),'UNSAFE_PUBLIC_REPO_STATE')
    run('Pending rights rejected',lambda r:patch(r,Q,lambda x:x['rights'].update(clearance='pending',license=None)),'SCHEMA')
    run('Synthetic provenance rejected even with no fixture marker',lambda r:patch(r,Q,lambda x:x['provenance'][0].update(kind='synthetic')),'SYNTHETIC_PROVENANCE')
    run('Full canonical methodology baseline required',lambda r:patch(r,METHOD,lambda x:x['factors'].pop()),'METHOD_BASELINE_INCOMPLETE')
    run('Unknown parent rejected',lambda r:patch(r,Q,lambda x:x.update(parent_id='COEX-T9999')),'BAD_PARENT')
    run('Missing allocation ledger rejected',lambda r:(r/LEDGER).unlink(),'MISSING_LEDGER')
    run('Unpaired content rejected',lambda r:(r/BODY).unlink(),'MISSING_BODY')
    run('Duplicate JSON keys rejected',lambda r:(r/Q).write_text('{"duplicate":1,"duplicate":2}'),'DUPLICATE_JSON_KEY')
    run('Symlink rejected from Git tree',lambda r:((r/Q).unlink(),(r/Q).symlink_to('../other.json')),'TREE_MODE')
    run('Executable canonical blob rejected',lambda r:os.chmod(r/Q,0o755),'TREE_MODE')
    run('Existing record deletion blocked',lambda r:(r/Q).unlink(),'DELETION_BLOCKED',base_data=True)
    run('Historical approved body mutation rejected',lambda r:(r/BODY).write_text('FICTIONAL altered body'),'HISTORICAL_REVISION_CHANGED',base_data=True)
    run('Historical methodology mutation rejected',lambda r:patch(r,METHOD,lambda x:x['lenses'][0].update(label='FICTIONAL changed lens')),'HISTORICAL_METHOD_CHANGED',base_data=True)
    run('Previously allocated provenance reassignment rejected',lambda r:(patch(r,Q,lambda x:x['provenance'][0].update(locator='FICTIONAL-reassignment')),patch(r,LEDGER,lambda x:x['allocations']['COEX-Q0001']['origin'].update(locator='FICTIONAL-reassignment'))),'ALLOCATION_REASSIGNED',base_data=True)
    run('Existing legacy reference removal rejected',lambda r:patch(r,Q,lambda x:x.pop('legacy_refs')),'LEGACY_REF_REMOVED',base_data=True)
    run('Registration cannot create published collection',lambda r:patch(r,entity_path('collection','COEX-P0001'),lambda x:x.update(publication_state='published')),'REGISTRATION_ONLY')
    def active_question(r):
        def change(x):
            x.update(lifecycle='active',discussion=deepcopy(next(z for z in FIX['entities'] if z.get('discussion'))['discussion']))
        patch(r,Q,change)
    run('Initial pilot cannot activate a canonical question Discussion',active_question,'PLANNED_ONLY')
    run('Canonical README change requires separate review',lambda r:(r/'registry/README.md').write_text('Fictional change'),'PROTECTED_PATH')

    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);repo=tmp/'repo';b=init(repo);proposed(repo);c=commit(repo)
        f=tmp/'approval.json';approve(f,b,c)
        # Deliberately alter working tree; the validator must read exact Git objects instead.
        (repo/Q).write_text('Not committed, must not influence validation')
        args=[sys.executable,str(ROOT/'scripts/validate_production.py'),'--repo',str(repo),'--base',b,'--candidate',c,'--approval',str(f),'--expected-owner',OWNER]
        res=subprocess.run(args,capture_output=True,text=True)
        check(res.returncode==0 and 'no merge or publication' in res.stdout,res.stdout+res.stderr)
        passed+=1;print('PASS | CLI reads committed blobs rather than mutable worktree')
        approve(f,b,c,lambda a:a.update(decision='declined'))
        res=subprocess.run(args,capture_output=True,text=True)
        check(res.returncode!=0 and 'APPROVAL_SCOPE' in res.stdout,res.stdout+res.stderr)
        passed+=1;print('PASS | CLI returns nonzero for declined approval')
    print(f'{passed}/{passed} production-format validation tests passed.',flush=True)
