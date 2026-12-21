"""Construct canonical synthetic snapshots in temp directories, then test the loader."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from load_canonical import load, verify_history, LoadError, strict_json
from storage_paths import entity_path, relationship_path, publication_paths, methodology_path, LAYOUT
from id_allocator import empty_ledger, plan_allocations
from validate_bundle import validate

FIX=ROOT/'tests/fixtures'
def put(root,path,data):
    target=root/path
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return target

def patch(root,path,fn):
    p=root/path; r=json.loads(p.read_text()); fn(r); put(root,path,r)

def make(root):
    root.mkdir(parents=True,exist_ok=True)
    b=json.loads((FIX/'valid-bundle.json').read_text())
    records=b['entities']+b['relationships']
    plan=plan_allocations(empty_ledger(),[{'kind':r['type'],'origin':{'kind':'synthetic','locator':'loader fixture only: '+r['id']}} for r in records])
    mapping=dict(zip([r['id'] for r in records],plan['assigned_ids']))
    def rewrite(v):
        if isinstance(v,dict):return {k:rewrite(x) for k,x in v.items()}
        if isinstance(v,list):return [rewrite(x) for x in v]
        if isinstance(v,str):
            for a,z in mapping.items():v=v.replace(a,z)
        return v
    b=rewrite(b)
    put(root,'fixture-only.json',{'fixture_only':True})
    put(root,LAYOUT['reserved_allocator_path'],plan['candidate'])
    for r,o in zip(b['entities']+b['relationships'],records):
        r['provenance'][0]['locator']='loader fixture only: '+o['id']
    for r in b['entities']:
        if 'content_path' in r:
            source=r['content_path']
            pub=deepcopy(b['publications'][0])
            pub.update(entity_id=r['id'],kind='content')
            pub['body_path']=source
            b['publications'].append(pub)
            r['content_path']=publication_paths(r['id'],'content',1)[1].as_posix()
        put(root,entity_path(r['type'],r['id']),r)
    for r in b['relationships']:put(root,relationship_path(r['id']),r)
    for p in b['publications']:
        meta,body=publication_paths(p['entity_id'],p['kind'],p['version'])
        source=FIX/p['body_path']
        p['body_path']=body.as_posix()
        put(root,meta,p)
        (root/body).write_bytes(source.read_bytes())
    for m in b['methodologies']:put(root,methodology_path(m['version']),m)
    return b

Q1=entity_path('research_question','COEX-Q0001')
Q2=entity_path('research_question','COEX-Q0002')
Q3=entity_path('research_question','COEX-Q0003')
T1=entity_path('subtopic','COEX-T0001')
E1=relationship_path('COEX-E0001')
M=methodology_path('0.0.0-synthetic')
P1,B1=publication_paths('COEX-Q0001','opening',1)
P2,B2=publication_paths('COEX-Q0002','synthesis',2)
LEDGER=LAYOUT['reserved_allocator_path']
passed=0

def run(name,mutation=None,code=None,history=False,stale=False):
    global passed
    with tempfile.TemporaryDirectory() as temp:
        base=Path(temp)/'base'; candidate=Path(temp)/'candidate'
        make(base)
        before=load(base)
        shutil.copytree(base,candidate)
        if mutation: mutation(candidate)
        try:
            actual=load(candidate)
            if history:verify_history(before,actual,'bogus' if stale else before.digest)
            if not code: assert len(actual.bundle['entities'])==11
        except LoadError as exc:
            assert exc.code==code, f'{name}: expected {code}, got {exc}'
        else:
            assert code is None, f'{name}: unexpectedly accepted'
        # Confirm the loader left the base unchanged.
        assert load(base).digest==before.digest
        passed+=1
        print('PASS | '+name)

run('Complete canonical fixture, all nine allocation prefixes')
run('Identical snapshot preserves history',history=True)
run('Stale complete trusted snapshot digest rejected',code='STALE_SNAPSHOT',history=True,stale=True)
run('Valid title refinement retains identity and historical revisions',lambda r:patch(r,Q1,lambda x:x.update(title='Synthetic refined title')),history=True)
run('Missing ledger',lambda r:(r/LEDGER).unlink(),'MISSING_LEDGER')
run('Non-synthetic marker rejected',lambda r:put(r,'fixture-only.json',{'fixture_only':False}),'FIXTURE_ONLY')
run('Non-synthetic record rejected',lambda r:patch(r,Q1,lambda x:x['provenance'][0].update(kind='editorial')),'FIXTURE_ONLY')
run('Duplicate JSON key',lambda r:(r/Q1).write_text('{"id":"COEX-Q0001","id":"COEX-Q0002"}'),'DUPLICATE_JSON_KEY')
run('Nonfinite JSON number',lambda r:(r/Q1).write_text('{"id":NaN}'),'NONFINITE_JSON')
run('Overflowing JSON number',lambda r:(r/Q1).write_text('{"value":1e400}'),'NONFINITE_JSON')
run('Malformed JSON',lambda r:(r/Q1).write_text('{'),'INVALID_JSON')
run('Invalid UTF-8 metadata',lambda r:(r/Q1).write_bytes(b'\xff'),'INVALID_JSON')
run('Unexpected alternate YAML record format',lambda r:(r/Q1.with_suffix('.yaml')).write_text('fixture: true'),'UNEXPECTED_FILE')
run('Record in wrong bucket',lambda r:(r/Q1).rename(r/Q1.with_name('COEX-Q0010.json')),'RECORD_PATH')
run('Misnamed methodology version',lambda r:(r/M).rename(r/M.with_name('0.1.json')),'RECORD_PATH')
run('Duplicate record copied under alternate path',lambda r:shutil.copyfile(r/Q1,r/Q1.with_name('copy.json')),'RECORD_PATH')
run('Symlink metadata rejected',lambda r:((r/Q1).unlink(),(r/Q1).symlink_to(r/Q2)),'SYMLINK')
run('Symlink directory rejected',lambda r:(r/'registry/alias').symlink_to(r/'registry/questions',target_is_directory=True),'SYMLINK')
run('Hard-linked metadata rejected',lambda r:(r/Q1.with_name('copy.json')).hardlink_to(r/Q1),'HARDLINK')
run('Traversal reference rejected',lambda r:patch(r,P1,lambda x:x.update(body_path='../other.md')),'BODY_PATH_MISMATCH')
run('Missing Markdown body',lambda r:(r/B1).unlink(),'MISSING_BODY')
run('Unpaired Markdown body',lambda r:(r/B1.with_name('orphan.md')).write_text('fixture'),'ORPHAN_BODY')
run('Empty Markdown body',lambda r:(r/B1).write_text('   '),'EMPTY_BODY')
run('Invalid UTF-8 Markdown',lambda r:(r/B1).write_bytes(b'\xff'),'INVALID_UTF8')
run('Cross-entity content reference',lambda r:patch(r,T1,lambda x:x.update(content_path=B1.as_posix())),'CONTENT_REFERENCE')
run('Graph parent validation integrated',lambda r:patch(r,Q1,lambda x:x.update(parent_id='COEX-T9999')),'BAD_PARENT')
run('Ledger record correspondence integrated',lambda r:(r/Q3).unlink(),'REGISTRY_LEDGER_MISMATCH')
run('Origin preservation integrated',lambda r:patch(r,Q3,lambda x:x['provenance'][0].update(locator='Changed synthetic locator')),'ORIGIN_NOT_PRESERVED')
run('Counter tampering integrated',lambda r:patch(r,LEDGER,lambda x:x['next_sequence'].update(Q=10)),'COUNTER_MISMATCH')
run('Historical body rewrite rejected',lambda r:(r/B1).write_text('Changed synthetic body'),'HISTORICAL_REVISION_CHANGED',history=True)
run('Historical revision metadata rewrite rejected',lambda r:patch(r,P2,lambda x:x.update(change_note='Changed fixture note')),'HISTORICAL_REVISION_CHANGED',history=True)
run('Historical methodology rewrite rejected',lambda r:patch(r,M,lambda x:x['lenses'][0].update(label='Synthetic revised label')),'HISTORICAL_METHOD_CHANGED',history=True)

def add_synthesis(r):
    p=json.loads((r/P2).read_text())
    p.update(version=3,previous_version=2,change_note='Synthetic version 3')
    meta,body=publication_paths('COEX-Q0002','synthesis',3)
    p['body_path']=body.as_posix()
    put(r,meta,p); (r/body).write_text('SYNTHETIC new revision')
run('New sequential revision accepted without rewriting prior versions',add_synthesis,history=True)

with tempfile.TemporaryDirectory() as temp:
    r=Path(temp)/'fixture';make(r); result=load(r)
    assert 'FIXTURE_RELEASE' in [code for code,_ in validate(result.bundle,r,release=True)]
    passed+=1;print('PASS | Loaded fixture remains barred from release')
print(f'{passed}/{passed} loader tests passed.')
