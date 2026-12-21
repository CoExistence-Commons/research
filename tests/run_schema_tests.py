"""Deterministic positive and negative tests against synthetic fixtures."""
from copy import deepcopy
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from validate_bundle import validate
BASE=json.loads((ROOT/'tests/fixtures/valid-bundle.json').read_text())
def record(b,id):return next(x for x in b['entities'] if x['id']==id)
def edge(b,id):return next(x for x in b['relationships'] if x['id']==id)
def pub(b,q,k,v):return next(x for x in b['publications'] if (x['entity_id'],x['kind'],x['version'])==(q,k,v))
results=[]
def test(name,mutator=None,expected=None,release=False):
 b=deepcopy(BASE)
 if mutator:mutator(b)
 actual=validate(b,ROOT/'tests/fixtures',release)
 codes=[c for c,_ in actual]
 passed=(not codes) if expected is None else expected in codes
 results.append((name,expected or 'PASS',codes,passed))
def move(b):
 r=record(b,'COEX-Q9001')
 before=(r['id'],r['public_path'],r['discussion'])
 r['parent_id']='COEX-T9002';r['order']=2
 assert before==(r['id'],r['public_path'],r['discussion'])
def duplicate_id(b):b['entities'].append(deepcopy(b['entities'][0]))
def duplicate_discussion(b):record(b,'COEX-Q9002')['discussion']=deepcopy(record(b,'COEX-Q9001')['discussion'])
def duplicate_sense(b):record(b,'COEX-LX9001')['definitions'].append(deepcopy(record(b,'COEX-LX9001')['definitions'][0]))
def duplicate_related(b):
 base=deepcopy(b['relationships'][0]);base.update(id='COEX-E9011',relationship='relates_to',rationale='synthetic relation',**{'from':'COEX-Q9001','to':'COEX-Q9002'});base.pop('target_sense_key',None)
 rev=deepcopy(base);rev.update(id='COEX-E9012',**{'from':'COEX-Q9002','to':'COEX-Q9001'})
 b['relationships'] += [base,rev]
def duplicate_doi(b):
 src=record(b,'COEX-B9001');src['doi']='10.1234/synthetic-test'
 dupe=deepcopy(src);dupe['id']='COEX-B9002';b['entities'].append(dupe)
def wrong_thread_repo(b):
 d=record(b,'COEX-Q9002')['discussion'];d.update(repository='another-fixture',permalink=f"https://github.com/{d['owner']}/another-fixture/discussions/{d['number']}")
def missing_v1(b):b['publications']=[p for p in b['publications'] if not(p['entity_id']=='COEX-Q9002' and p['kind']=='synthesis' and p['version']==1)]
def invalid_path(b):pub(b,'COEX-Q9001','opening',1)['body_path']='content/missing.md'
def fake_nonsynthetic(b):b['fixture_only']=False
def lineage_cycle(b):
 for rid in ('COEX-Q9001','COEX-Q9002'):record(b,rid)['lifecycle']='retired'
 a=deepcopy(b['relationships'][6]);a.update(id='COEX-E9011',relationship='supersedes',**{'from':'COEX-Q9001','to':'COEX-Q9002'})
 z=deepcopy(a);z.update(id='COEX-E9012',**{'from':'COEX-Q9002','to':'COEX-Q9001'})
 b['relationships'] += [a,z]
def draft_exposure(b):
 b['fixture_only']=False
 record(b,'COEX-Q9003')['publication_state']='draft'
test('Valid bundle: planned question; active opening without synthesis; versioned synthesis; shared source/term; intellectual cycle')
test('Reparent active question without change to permanent ID, route, or Discussion',move)
test('Duplicate ID',duplicate_id,'DUPLICATE_ID')
test('Excess leading zero in identifier sequence',lambda b:record(b,'COEX-Q9003').update(id='COEX-Q09003'),'NONCANONICAL_ID_WIDTH')
test('Replacement lineage cycle',lineage_cycle,'LINEAGE_CYCLE')
test('Malformed ID',lambda b:record(b,'COEX-Q9001').update(id='Q9001'),'SCHEMA')
test('Dangling primary parent',lambda b:record(b,'COEX-Q9001').update(parent_id='COEX-T9999'),'BAD_PARENT')
test('Wrong parent type',lambda b:record(b,'COEX-Q9001').update(parent_id='COEX-S9001'),'SCHEMA')
test('Duplicate live sibling order',lambda b:record(b,'COEX-Q9002').update(order=1),'DUPLICATE_SIBLING_ORDER')
test('Active question without canonical Discussion',lambda b:record(b,'COEX-Q9001').update(discussion=None),'SCHEMA')
test('Planned question with Discussion',lambda b:record(b,'COEX-Q9003').update(discussion=deepcopy(record(b,'COEX-Q9001')['discussion'])),'SCHEMA')
test('Duplicate canonical Discussion mapping',duplicate_discussion,'DUPLICATE_DISCUSSION')
test('Inconsistent Discussion permalink',lambda b:record(b,'COEX-Q9001')['discussion'].update(permalink='https://github.com/example/example/discussions/999'),'DISCUSSION_URL_MISMATCH')
test('Two canonical Discussion repositories',wrong_thread_repo,'MULTIPLE_DISCUSSION_REPOS')
test('Public path does not match permanent ID',lambda b:record(b,'COEX-Q9001').update(public_path='/research/COEX-Q9999/'),'PATH_ID_MISMATCH')
test('Dangling edge endpoint',lambda b:edge(b,'COEX-E9007').update(to='COEX-Q9999'),'DANGLING_EDGE')
test('Supports a question instead of a proposition',lambda b:edge(b,'COEX-E9005').update(to='COEX-Q9001'),'EDGE_ENDPOINT_TYPE')
test('Citation lacks locator',lambda b:edge(b,'COEX-E9003').pop('citation_locator'),'SCHEMA')
test('Duplicate symmetric intellectual edge',duplicate_related,'DUPLICATE_SYMMETRIC_EDGE')
test('Nonexistent Lexikon sense',lambda b:edge(b,'COEX-E9001').update(target_sense_key='s9999'),'INVALID_SENSE_TARGET')
test('Duplicate Lexikon sense',duplicate_sense,'DUPLICATE_SENSE')
test('Duplicate DOI',duplicate_doi,'DUPLICATE_DOI')
test('Unknown factor under methodology revision',lambda b:edge(b,'COEX-E9009').update(methodology_version='9.9.9'),'UNKNOWN_FACTOR_VERSION')
def omit_assessments(b):
 for rec in b['publications']:
  if rec['kind']=='synthesis':
   for key in ('lens_assessments','factor_assessments','principle_assessments','unresolved_disagreements'):
    rec.pop(key,None)
def short_method_version(b):
 b['methodologies'][0]['version']='0.11-synthetic'
 for rec in b['publications']+b['relationships']:
  if 'methodology_version' in rec:rec['methodology_version']='0.11-synthetic'
def duplicate_lens(b):
 assessments=pub(b,'COEX-Q9002','synthesis',2)['lens_assessments']
 assessments.append(deepcopy(assessments[0]))
def duplicate_factor(b):
 assessments=pub(b,'COEX-Q9002','synthesis',2)['factor_assessments']
 assessments.append(deepcopy(assessments[0]))
def unknown_principle(b):
 pub(b,'COEX-Q9002','synthesis',2)['principle_assessments']=[{'principle_id':'AP-UNKNOWN','assessment':'Synthetic test only.'}]
test('Partial structured lens metadata is permitted',lambda b:pub(b,'COEX-Q9002','synthesis',2)['lens_assessments'].pop())
test('No assessment arrays required in synthesis metadata',omit_assessments)
test('Existing full structured metadata remains valid')
test('Two-component methodology version supported across definitions and references',short_method_version)
test('Unknown lens still rejected',lambda b:pub(b,'COEX-Q9002','synthesis',2)['lens_assessments'][0].update(lens_id='L99'),'UNKNOWN_LENS_REFERENCE')
test('Duplicate lens still rejected',duplicate_lens,'DUPLICATE_LENS_ASSESSMENT')
test('Unknown factor still rejected',lambda b:pub(b,'COEX-Q9002','synthesis',2)['factor_assessments'][0].update(factor_id='F999'),'UNKNOWN_METHOD_REFERENCE')
test('Duplicate factor still rejected',duplicate_factor,'DUPLICATE_METHOD_ASSESSMENT')
test('Unknown principle still rejected',unknown_principle,'UNKNOWN_METHOD_REFERENCE')
test('Synthesis requires methodology version',lambda b:pub(b,'COEX-Q9002','synthesis',2).pop('methodology_version'),'SCHEMA')
test('Synthesis requires material cutoff',lambda b:pub(b,'COEX-Q9002','synthesis',2).pop('material_cutoff'),'SCHEMA')
test('Unknown methodology still rejected',lambda b:pub(b,'COEX-Q9002','synthesis',2).update(methodology_version='9.9'),'UNKNOWN_METHODOLOGY')
test('Unapproved methodology cannot underpin approved or published synthesis',lambda b:b['methodologies'][0].update(publication_state='draft'),'UNAPPROVED_METHODOLOGY')
test('Version chain gap',missing_v1,'VERSION_GAP')
test('Incorrect predecessor',lambda b:pub(b,'COEX-Q9002','synthesis',2).update(previous_version=None),'BAD_PREVIOUS_VERSION')
test('Nonexistent Markdown body',invalid_path,'BODY_PATH')
test('Publication without approval',lambda b:pub(b,'COEX-Q9001','opening',1).pop('approved_by'),'SCHEMA')
test('Rights pending on published research',lambda b:record(b,'COEX-Q9001')['rights'].update(clearance='pending'),'SCHEMA')
test('Wrong original content licence',lambda b:record(b,'COEX-Q9001')['rights'].update(license='CC-BY-4.0'),'SCHEMA')
test('Question reports published synthesis that does not exist',lambda b:record(b,'COEX-Q9001').update(synthesis_status='published'),'MISSING_PUBLISHED_SYNTHESIS')
test('Synthetic bundle blocked by release gate',expected='FIXTURE_RELEASE',release=True)
test('Synthetic provenance blocked even if flag removed',fake_nonsynthetic,'SYNTHETIC_PROVENANCE',release=True)
test('Draft content rejected by release checks',draft_exposure,'UNSAFE_PUBLIC_REPO_STATE',release=True)
test('Incomplete actual factor methodology blocked in release mode',fake_nonsynthetic,'METHOD_BASELINE_INCOMPLETE',release=True)
for name,expected,codes,passed in results:
 print(('PASS' if passed else 'FAIL')+f' | {name} | expected {expected} | observed '+(', '.join(dict.fromkeys(codes)) or 'PASS'))
print(f'\n{sum(x[3] for x in results)}/{len(results)} tests passed')
raise SystemExit(not all(x[3] for x in results))
