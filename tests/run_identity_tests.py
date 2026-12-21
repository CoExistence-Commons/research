"""Fictional in-memory identity-layer tests; no research is registered."""
from copy import deepcopy
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from id_allocator import (KINDS, IdentityError, empty_ledger, ledger_digest,
    match_registry, plan_allocations, plan_retirement, validate_ledger, verify_transition)

RESULTS=[]
def ok(name,fn):
    try:
        fn();RESULTS.append((name,True))
    except Exception as exc:
        print(f'{name}: {exc}');RESULTS.append((name,False))
def rejects(code,fn):
    try:fn()
    except IdentityError as exc:
        assert exc.code==code,(code,exc.code,str(exc))
    else:raise AssertionError(f'Expected {code}')
def request(kind,key):
    return {'kind':kind,'origin':{'kind':'synthetic','locator':f'fictional-registration/{key}'}}
def make_record(identifier,entry):
    # Minimal identity projection only, not a full research entity or release record.
    r={'id':identifier,'type':entry['kind'],'provenance':[deepcopy(entry['origin'])]}
    if entry['kind']=='relationship':
        r.update(relationship='relates_to',**{'from':'COEX-Q0001','to':'COEX-Q0002'},
                 publication_state='withdrawn' if entry['status']=='retired' else 'approved')
    else:
        r.update(title='Fictional question or other record',lifecycle='retired' if entry['status']=='retired' else 'planned')
        if entry['kind']=='research_question':
            r.update(public_path=f'/research/{identifier}/',parent_id='COEX-T0001',order=1,discussion=None,
                     legacy_refs=[{'system':'other','kind':'other','value':'fictional-original/'+identifier}])
    return r
def records(ledger):return [make_record(i,x) for i,x in ledger['allocations'].items()]
def row(rs,identifier):return next(r for r in rs if r['id']==identifier)
EMPTY=empty_ledger()
PLAN=plan_allocations(EMPTY,[request('collection','p'),request('section','s'),request('subtopic','t1'),
     request('subtopic','t2'),request('research_question','q1'),request('research_question','q2'),
     request('relationship','edge')])
BASE=PLAN['candidate']; OLD=records(BASE)
Q='COEX-Q0001'; E='COEX-E0001'
def verify(base=BASE,candidate=None,before=None,after=None,digest=None):
    if candidate is None:candidate=deepcopy(base)
    if before is None:before=deepcopy(OLD)
    if after is None:after=deepcopy(before)
    if digest is None:digest=ledger_digest(base)
    verify_transition(base,candidate,before,after,digest)
def ledger_mutate(code,mutator):
    c=deepcopy(BASE);mutator(c);rejects(code,lambda:validate_ledger(c))
def record_mutate(code,mutator):
    c=deepcopy(OLD);mutator(c);rejects(code,lambda:verify(after=c))
def full_prefix_test():
    plan=plan_allocations(EMPTY,[request(k,k) for k in KINDS])
    assert set(plan['assigned_ids'])=={f'COEX-{p}0001' for p in KINDS.values()}
    verify_transition(EMPTY,plan['candidate'],[],records(plan['candidate']),plan['base_digest'])
def assert_equal(a,b):assert a==b,(a,b)
ok('Empty ledger starts all nine independent counters at 1',lambda:(validate_ledger(EMPTY),assert_equal(set(EMPTY['next_sequence'].values()),{1})))
ok('All nine entity and edge prefixes allocate independently',full_prefix_test)
ok('First plan preserves the unmodified base',lambda:assert_equal(EMPTY,empty_ledger()))
ok('Initial candidate and identity records validate together',lambda:verify_transition(EMPTY,BASE,[],OLD,PLAN['base_digest']))
ok('Questions receive consecutive IDs in supplied reviewed order',lambda:assert_equal([i for i in PLAN['assigned_ids'] if i.startswith('COEX-Q')],['COEX-Q0001','COEX-Q0002']))
def scale_test():
    # Hypothetical inputs only; no real register or source list used.
    plan=plan_allocations(empty_ledger(),[request('research_question',f'large-fixture-{n}') for n in range(10001)])
    assert_equal(plan['assigned_ids'][8577],'COEX-Q8578')
    assert_equal(plan['assigned_ids'][9998],'COEX-Q9999')
    assert_equal(plan['assigned_ids'][9999],'COEX-Q10000')
    assert_equal(plan['candidate']['next_sequence']['Q'],10002)
    match_registry(plan['candidate'],records(plan['candidate']))
ok('8,578-scale hypothetical allocation and expansion beyond 9,999',scale_test)
ok('Plan refuses duplicate registration origin in one batch',lambda:rejects('DUPLICATE_ORIGIN',lambda:plan_allocations(EMPTY,[request('research_question','same'),request('research_question','same')])))
ok('Plan refuses previously allocated registration origin',lambda:rejects('DUPLICATE_ORIGIN',lambda:plan_allocations(BASE,[request('research_question','q1')])))
ok('Plan refuses unknown type',lambda:rejects('UNKNOWN_KIND',lambda:plan_allocations(BASE,[request('unknown','x')])))
ok('Counter rollback rejected',lambda:ledger_mutate('COUNTER_MISMATCH',lambda c:c['next_sequence'].update(Q=2)))
ok('Counter jump without records rejected',lambda:ledger_mutate('COUNTER_MISMATCH',lambda c:c['next_sequence'].update(Q=4)))
ok('Missing prefix counter rejected',lambda:ledger_mutate('COUNTERS',lambda c:c['next_sequence'].pop('Q')))
ok('Boolean counter rejected',lambda:ledger_mutate('COUNTER_VALUE',lambda c:c['next_sequence'].update(Q=True)))
ok('Allocation gaps rejected',lambda:ledger_mutate('ALLOCATION_GAP',lambda c:c['allocations'].pop(Q)))
ok('Invalid zero ID rejected',lambda:ledger_mutate('ID_FORMAT',lambda c:c['allocations'].update({'COEX-Q0000':deepcopy(c['allocations'][Q])})))
ok('Incorrect type/prefix rejected',lambda:ledger_mutate('TYPE_PREFIX',lambda c:c['allocations'][Q].update(kind='section')))
ok('Disallowed origin representation rejected',lambda:ledger_mutate('ORIGIN_SHAPE',lambda c:c['allocations'][Q].update(origin={'kind':'synthetic'})))
ok('Ledger IDs and records must correspond',lambda:record_mutate('REGISTRY_LEDGER_MISMATCH',lambda rs:rs.pop()))
ok('Duplicate registry ID rejected',lambda:record_mutate('DUPLICATE_RECORD',lambda rs:rs.append(deepcopy(rs[0]))))
ok('Unallocated record rejected',lambda:record_mutate('REGISTRY_LEDGER_MISMATCH',lambda rs:rs.append(dict(row(rs,Q),id='COEX-Q0003'))))
ok('Original registration provenance cannot be stripped',lambda:record_mutate('ORIGIN_NOT_PRESERVED',lambda rs:row(rs,Q).update(provenance=[])))
def reassign():
    c=deepcopy(BASE); r=deepcopy(OLD); origin=request('research_question','different')['origin']
    c['allocations'][Q]['origin']=origin
    row(r,Q)['provenance']=[origin]
    rejects('ALLOCATION_REASSIGNED',lambda:verify(candidate=c,after=r))
ok('Reassigning ledger origin rejected even when record rewritten to match',reassign)
def removal():
    c=deepcopy(BASE);c['allocations'].pop('COEX-Q0002');c['next_sequence']['Q']=2
    r=[x for x in OLD if x['id']!='COEX-Q0002']
    rejects('ALLOCATION_REMOVED',lambda:verify(candidate=c,after=r))
ok('Deleting highest allocated ID and rolling counter back rejected historically',removal)
ok('Title refinement, parent move and reorder preserve ID',lambda:verify(after=[dict(r,title='Refined fictional question',parent_id='COEX-T0002',order=7) if r['id']==Q else r for r in OLD]))
ok('Stable public path cannot be changed',lambda:record_mutate('PUBLIC_PATH_CHANGED',lambda rs:row(rs,Q).update(public_path='/research/COEX-Q9999/')))
ok('Legacy references cannot disappear',lambda:record_mutate('LEGACY_REF_REMOVED',lambda rs:row(rs,Q).update(legacy_refs=[])))
def add_legacy():
    rs=deepcopy(OLD);row(rs,Q)['legacy_refs'].append({'system':'other','kind':'other','value':'fictional-extra'})
    verify(after=rs)
ok('Additional verified legacy references can be appended',add_legacy)
def retirement():
    c=plan_retirement(BASE,Q);r=deepcopy(OLD);row(r,Q)['lifecycle']='retired'
    verify(candidate=c,after=r)
    assert_equal(c['next_sequence'],BASE['next_sequence'])
    next_plan=plan_allocations(c,[request('research_question','new-after-retirement')])
    assert_equal(next_plan['assigned_ids'],['COEX-Q0003'])
    rejects('DUPLICATE_ORIGIN',lambda:plan_allocations(c,[request('research_question','q1')]))
    return c,r
ok('Retirement preserves identity and next allocation never recycles ID',retirement)
def reactivation():
    c,r=retirement()
    rejects('REACTIVATION',lambda:verify_transition(c,BASE,r,OLD,ledger_digest(c)))
ok('Retired identity cannot be reactivated by rewriting both records',reactivation)
ok('Retirement without corresponding record lifecycle rejected',lambda:rejects('RETIREMENT_MISMATCH',lambda:verify(candidate=plan_retirement(BASE,Q))))
ok('Retired record without ledger retirement rejected',lambda:record_mutate('RETIREMENT_MISMATCH',lambda rs:row(rs,Q).update(lifecycle='retired')))
def mapped():
    b=deepcopy(OLD); r=row(b,Q);r.update(lifecycle='active',discussion={'owner':'fictional','repository':'fictional','number':1,'node_id':'fictional-node','permalink':'https://github.com/fictional/fictional/discussions/1'})
    return b
def activation():
    b=mapped();verify(after=b)
    c=deepcopy(b);row(c,Q)['title']='Refined fictional title';verify(before=b,after=c)
ok('First activation and later title refinement preserve mapping',activation)
def change_discussion():
    b=mapped();c=deepcopy(b);row(c,Q)['discussion']['number']=2
    rejects('DISCUSSION_CHANGED',lambda:verify(before=b,after=c))
ok('Existing canonical discussion cannot be silently remapped',change_discussion)
def erase_discussion():
    b=mapped();c=deepcopy(b);row(c,Q)['discussion']=None
    rejects('DISCUSSION_CHANGED',lambda:verify(before=b,after=c))
ok('Existing canonical discussion cannot disappear',erase_discussion)
ok('Relationship endpoints immutable for allocated relationship ID',lambda:record_mutate('EDGE_REASSIGNED',lambda rs:row(rs,E).update(to='COEX-T0001')))
def edge_retirement():
    c=plan_retirement(BASE,E);rejects('RETIRED_EDGE_NOT_WITHDRAWN',lambda:verify(candidate=c))
    r=deepcopy(OLD);row(r,E)['publication_state']='withdrawn';verify(candidate=c,after=r)
ok('Retired relationship retained and withdrawn',edge_retirement)
def stale():
    a=plan_allocations(BASE,[request('research_question','concurrent-a')])
    b=plan_allocations(BASE,[request('research_question','concurrent-b')])
    assert_equal(a['assigned_ids'],b['assigned_ids'])
    accepted=a['candidate'];current=records(accepted)
    rejects('STALE_BASE',lambda:verify_transition(accepted,b['candidate'],current,records(b['candidate']),b['base_digest']))
    renewed=plan_allocations(accepted,[request('research_question','concurrent-b')])
    assert_equal(renewed['assigned_ids'],['COEX-Q0004'])
    verify_transition(accepted,renewed['candidate'],current,records(renewed['candidate']),renewed['base_digest'])
ok('Concurrent stale plan rejected, retry from accepted ledger allocates next ID',stale)

for name,passed in RESULTS:print(('PASS' if passed else 'FAIL')+' | '+name)
print(f'{sum(x[1] for x in RESULTS)}/{len(RESULTS)} identity tests passed')
raise SystemExit(not all(x[1] for x in RESULTS))
