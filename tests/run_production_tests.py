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
from validate_production import validate_candidate, validate_maintenance, validate_structure, LoadError
from id_allocator import empty_ledger,plan_allocations,plan_retirement
from storage_paths import entity_path,relationship_path,publication_paths,methodology_path,LAYOUT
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

# Rehearse scoped maintenance against already accepted FICTIONAL histories.
# No actual registrations, credentials, remotes, public records or live approval.
PILOT_IDS=['COEX-P0001','COEX-S0001','COEX-T0001','COEX-Q0001']
QID=PILOT_IDS[-1]
TID=PILOT_IDS[-2]
T2='COEX-T0002'
maintenance_passed=0

def rectify(repo):
    patch(repo,Q,lambda r:r.update(title='FICTIONAL corrected title',summary='FICTIONAL corrected wording'))

def withdraw(repo,ids):
    ledger=json.loads((repo/LEDGER).read_text())
    for rid in ids:
        kind=ledger['allocations'][rid]['kind']
        patch(repo,entity_path(kind,rid),lambda r:r.update(lifecycle='retired',publication_state='withdrawn'))
        ledger=plan_retirement(ledger,rid)
    put(repo,LEDGER,ledger)

def add_topic(repo):
    rec=json.loads((repo/TOP).read_text())
    rec.update(id=T2,title='FICTIONAL second topic',order=2,provenance=[{'kind':'editorial','locator':'FICTIONAL-TEST:'+T2}])
    rec.pop('content_path',None)
    ledger=json.loads((repo/LEDGER).read_text())
    plan=plan_allocations(ledger,[{'kind':'subtopic','origin':rec['provenance'][0]}])
    check(plan['assigned_ids']==[T2],'Unexpected fictional allocation')
    put(repo,LEDGER,plan['candidate']);put(repo,entity_path('subtopic',T2),rec)

def add_edge(repo):
    rid='COEX-E0001';edge=deepcopy(FIX['relationships'][0]);edge.pop('target_sense_key',None)
    edge.update(id=rid,publication_state='approved',relationship='relates_to',**{'from':QID,'to':TID},
                provenance=[{'kind':'editorial','locator':'FICTIONAL-TEST:'+rid}])
    ledger=json.loads((repo/LEDGER).read_text())
    allocated=plan_allocations(ledger,[{'kind':'relationship','origin':edge['provenance'][0]}])
    check(allocated['assigned_ids']==[rid],'Wrong fictional relation allocation')
    put(repo,LEDGER,allocated['candidate']);put(repo,relationship_path(rid),edge)


def relocate(repo):
    patch(repo,Q,lambda r:r.update(parent_id=T2,order=2))

def run_maintenance(label,mutate,*,operation='correction',targets=(QID,),code=None,base_mutate=None,stale=False,extra_commit=False,
                    registration_reject=False,worktree_mutate=False):
    global maintenance_passed
    with tempfile.TemporaryDirectory(prefix='coex-fictional-maintenance-') as tmp:
        repo=Path(tmp)/'repo';init(repo);proposed(repo)
        if base_mutate:base_mutate(repo)
        b=commit(repo);git(repo,'update-ref','refs/heads/main',b)
        check(not git(repo,'remote'),'Fictional repository must have no remotes')
        original=load(repo,production=True)
        mutate(repo);h=commit(repo)
        if extra_commit:h=commit(repo)
        if stale:git(repo,'update-ref','refs/heads/main',h)
        if worktree_mutate:(repo/Q).write_text('FICTIONAL uncommitted corruption')
        refs=git(repo,'show-ref');status=git(repo,'status','--porcelain')
        try:
            result=validate_maintenance(repo,b,h,operation=operation,targets=targets)
        except LoadError as exc:
            check(exc.code==code,f'{label}: expected {code}; got {exc}')
        else:
            check(code is None,f'{label}: invalid proposal accepted')
            check(result['base_commit']==b and result['candidate_commit']==h,'Revision binding failed')
            check(result['operation']==operation and result['targets']==list(targets),'Operation scope binding failed')
            check(result['base_snapshot_sha256']==original.digest,'Trusted snapshot mismatch')
            # Compare exact Git blob IDs for historical metadata and prose.
            for path in (PUB,BODY,METHOD):
                check(git(repo,'rev-parse',f'{b}:{path}')==git(repo,'rev-parse',f'{h}:{path}'),'Historical blob changed')
            if operation=='correction':
                check(git(repo,'rev-parse',f'{b}:{LEDGER}')==git(repo,'rev-parse',f'{h}:{LEDGER}'),'Correction changed ledger bytes')
            else:
                ledger=json.loads(git(repo,'show',f'{h}:{LEDGER}'))
                check(ledger['next_sequence']==original.ledger['next_sequence'],'Withdrawal advanced allocation counter')
                check(set(ledger['allocations'])==set(original.ledger['allocations']),'Withdrawal deleted allocation')
                expected=original.ledger
                for target in targets:expected=plan_retirement(expected,target)
                check(ledger==expected,'Withdrawal changed unapproved allocation history')
                for target in targets:
                    old=original.ledger['allocations'][target]
                    try:plan_allocations(ledger,[{'kind':old['kind'],'origin':old['origin']}])
                    except ValueError as exc:check(getattr(exc,'code',None)=='DUPLICATE_ORIGIN','Wrong reuse rejection')
                    else:raise AssertionError('Retired origin was recycled')
            if registration_reject:
                try:validate_structure(repo,b,h)
                except LoadError as exc:check(exc.code=='REGISTRATION_ONLY','Registration route did not reject withdrawal')
                else:raise AssertionError('Ordinary registration path accepted withdrawal')
        check(git(repo,'show-ref')==refs and git(repo,'status','--porcelain')==status,'Maintenance checker modified repository')
    maintenance_passed+=1;print('PASS | '+label,flush=True)


def maintenance_cases():
    run_maintenance('Pilot correction preserves exact ledger, historical blobs and base',rectify,worktree_mutate=True)
    run_maintenance('Approved topic title correction retains existing approved body and metadata',lambda r:patch(r,TOP,lambda x:x.update(title='FICTIONAL corrected topic')),targets=(TID,))
    run_maintenance('Scoped reparenting and ordering preserves identity and route',relocate,base_mutate=add_topic)
    run_maintenance('Withdraw planned question: retain record, origin, history, counters and refuse ID origin reuse',lambda r:withdraw(r,[QID]),operation='withdrawal',registration_reject=True)
    run_maintenance('Withdraw entire fictional hierarchy atomically without deleting approved methodology or prior prose',lambda r:withdraw(r,PILOT_IDS),operation='withdrawal',targets=PILOT_IDS,registration_reject=True)
    run_maintenance('Withdraw parent only: live child blocks operation',lambda r:withdraw(r,[TID]),operation='withdrawal',targets=(TID,),code='MAINTENANCE_DEPENDENCY')
    run_maintenance('Correction cannot move question under a retired topic',relocate,base_mutate=lambda r:(add_topic(r),withdraw(r,[T2])),code='MAINTENANCE_DEPENDENCY')
    run_maintenance('Correction cannot register an unrelated additional topic',lambda r:(rectify(r),add_topic(r)),code='MAINTENANCE_SCOPE')
    run_maintenance('Correction requires exact existing target',rectify,targets=('COEX-Q9999',),code='MAINTENANCE_TARGET')
    run_maintenance('Duplicate scope target refused',rectify,targets=(QID,QID),code='MAINTENANCE_TARGETS')
    run_maintenance('Unknown maintenance operation refused',rectify,operation='publish',code='MAINTENANCE_OPERATION')
    run_maintenance('Correction refuses an untouched target and unrelated changes',rectify,targets=(TID,),code='CORRECTION_FIELDS')
    run_maintenance('Correction refuses unrelated workflow or executable path',lambda r:(rectify(r),(r/'unexpected.py').write_text('FICTIONAL never execute')),code='PROTECTED_PATH')
    run_maintenance('Correction cannot rewrite ledger even with equal allocation semantics',lambda r:(rectify(r),(r/LEDGER).write_text(json.dumps(json.loads((r/LEDGER).read_text())))),code='MAINTENANCE_SCOPE')
    run_maintenance('Correction cannot alter provenance notes',lambda r:(rectify(r),patch(r,Q,lambda x:x['provenance'][0].update(note='FICTIONAL changed provenance'))),code='CORRECTION_FIELDS')
    run_maintenance('Correction cannot remove legacy references',lambda r:patch(r,Q,lambda x:x.pop('legacy_refs')),code='LEGACY_REF_REMOVED')
    run_maintenance('Correction cannot alter attribution',lambda r:patch(r,Q,lambda x:x['attribution'][0].update(name='FICTIONAL other author')),code='CORRECTION_FIELDS')
    run_maintenance('Withdrawal must retain the allocation and set ledger status',lambda r:patch(r,Q,lambda x:x.update(lifecycle='retired',publication_state='withdrawn')),operation='withdrawal',code='RETIREMENT_MISMATCH')
    run_maintenance('Withdrawal cannot also register a record',lambda r:(withdraw(r,[QID]),add_topic(r)),operation='withdrawal',code='WITHDRAWAL_LEDGER')
    run_maintenance('Withdrawal cannot disguise a title correction',lambda r:(withdraw(r,[QID]),rectify(r)),operation='withdrawal',code='WITHDRAWAL_FIELDS')
    run_maintenance('Withdrawal cannot delete the original record',lambda r:(r/Q).unlink(),operation='withdrawal',code='DELETION_BLOCKED')
    run_maintenance('Withdrawal cannot rewrite accepted prior prose',lambda r:(withdraw(r,[QID]),(r/BODY).write_text('FICTIONAL rewritten history')),operation='withdrawal',code='HISTORICAL_REVISION_CHANGED')
    run_maintenance('Correction cannot rewrite methodology',lambda r:(rectify(r),patch(r,METHOD,lambda x:x['lenses'][0].update(label='FICTIONAL new label'))),code='HISTORICAL_METHOD_CHANGED')
    run_maintenance('Stale base rejects maintenance',rectify,stale=True,code='STALE_MAIN')
    run_maintenance('Multiple proposal commits rejected',rectify,extra_commit=True,code='CANDIDATE_PARENT')
    run_maintenance('Withdrawn identity cannot be reactivated',lambda r:(patch(r,Q,lambda x:x.update(lifecycle='planned',publication_state='approved')),patch(r,LEDGER,lambda x:x['allocations'][QID].update(status='registered'))),base_mutate=lambda r:withdraw(r,[QID]),code='REACTIVATION')
    run_maintenance('Cannot correct an already retired record',rectify,base_mutate=lambda r:withdraw(r,[QID]),code='MAINTENANCE_STATE')
    run_maintenance('Published entity withdrawal outside pilot scope',lambda r:withdraw(r,[PILOT_IDS[0]]),operation='withdrawal',targets=(PILOT_IDS[0],),base_mutate=lambda r:patch(r,entity_path('collection',PILOT_IDS[0]),lambda x:x.update(publication_state='published')),code='MAINTENANCE_STATE')
    run_maintenance('Active question with Discussion not subject to initial pilot maintenance',lambda r:withdraw(r,[QID]),operation='withdrawal',base_mutate=lambda r:patch(r,Q,lambda x:x.update(lifecycle='active',discussion=deepcopy(next(z for z in FIX['entities'] if z.get('discussion'))['discussion']))),code='PILOT_MAINTENANCE_SCOPE')
    run_maintenance('Withdrawal blocked by non-withdrawn relationship',lambda r:withdraw(r,[QID]),operation='withdrawal',base_mutate=add_edge,code='MAINTENANCE_DEPENDENCY')
    run_maintenance('Withdrawal blocked by related approved publication on another entity',lambda r:withdraw(r,[QID]),operation='withdrawal',base_mutate=lambda r:patch(r,PUB,lambda x:x.update(related_record_ids=[QID])),code='MAINTENANCE_DEPENDENCY')
    run_maintenance('Canonical route cannot be substituted',lambda r:patch(r,Q,lambda x:x.update(public_path='/research/COEX-Q0002/')),code='PATH_ID_MISMATCH')
    local_lifecycle_merge()
    print(f'{maintenance_passed}/{maintenance_passed} pilot correction and withdrawal rehearsals passed.',flush=True)


def local_lifecycle_merge():
    """Rehearse exact local merge history, wholly separate from real GitHub."""
    from check_repository import check_binding
    global maintenance_passed
    with tempfile.TemporaryDirectory(prefix='coex-fictional-maintenance-merge-') as tmp:
        repo=Path(tmp)/'repo';b=init(repo);proposed(repo);h=commit(repo)
        validate_structure(repo,b,h)
        git(repo,'switch','main');git(repo,'merge','--no-ff','-m','FICTIONAL initial acceptance','candidate')
        registered=git(repo,'rev-parse','HEAD');check_binding(repo,b,h,registered)
        original=load(repo,production=True);check(not git(repo,'remote'),'Must have no remote')
        b=registered;git(repo,'switch','-c','fictional-correction');rectify(repo);h=commit(repo)
        validated=validate_maintenance(repo,b,h,operation='correction',targets=[QID])
        git(repo,'switch','main');git(repo,'merge','--no-ff','-m','FICTIONAL correction acceptance','fictional-correction')
        corrected=git(repo,'rev-parse','HEAD');check_binding(repo,b,h,corrected)
        check(load(repo,production=True).digest==validated['candidate_snapshot_sha256'],'Merged correction snapshot mismatch')
        b=corrected;git(repo,'switch','-c','fictional-withdrawal');withdraw(repo,[QID]);h=commit(repo)
        validated=validate_maintenance(repo,b,h,operation='withdrawal',targets=[QID])
        git(repo,'switch','main');git(repo,'merge','--no-ff','-m','FICTIONAL withdrawal acceptance','fictional-withdrawal')
        retired=git(repo,'rev-parse','HEAD');check_binding(repo,b,h,retired)
        final=load(repo,production=True)
        check(final.digest==validated['candidate_snapshot_sha256'],'Merged withdrawal snapshot mismatch')
        check(final.ledger==plan_retirement(original.ledger,QID),'Final allocation history differs')
        r=json.loads((repo/Q).read_text());check(r['title']=='FICTIONAL corrected title' and r['public_path']==f'/research/{QID}/','Correction or route lost after retirement')
        check(r['lifecycle']=='retired' and r['publication_state']=='withdrawn','Wrong final status')
        check(git(repo,'show',f'{registered}:{Q}')!=git(repo,'show',f'{corrected}:{Q}'),'No historic correction retained')
        for path in (PUB,BODY,METHOD):check(git(repo,'rev-parse',f'{registered}:{path}')==git(repo,'rev-parse',f'{retired}:{path}'),'Historical blob changed')
        new=plan_allocations(final.ledger,[{'kind':'research_question','origin':{'kind':'editorial','locator':'FICTIONAL-TEST:other-question'}}])
        check(new['assigned_ids']==['COEX-Q0002'],'Retired ID was recycled')
        check(not git(repo,'remote') and not git(repo,'status','--porcelain'),'Fictional repository state unexpected')
    maintenance_passed+=1;print('PASS | Sequential fictional registration, correction and withdrawal merges retain reviewed tree, prior commits and next unused ID',flush=True)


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

    maintenance_cases()
