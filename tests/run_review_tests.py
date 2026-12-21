"""Synthetic actor/state-transition cases; not a GitHub permissions test."""
from pathlib import Path
import json,sys
from copy import deepcopy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from review_simulation import Actor,Change,Denied
F=ROOT/'tests/fixtures'
BASE=json.loads((F/'valid-bundle.json').read_text())
owner=Actor('fixture-owner','owner')
alice=Actor('fixture-contributor-A','contributor')
bob=Actor('fixture-contributor-B','contributor')
r1=Actor('fixture-reviewer-1','trusted_reviewer')
r2=Actor('fixture-reviewer-2','trusted_reviewer')
mod=Actor('fixture-moderator','moderator')
vol=Actor('fixture-volunteer','volunteer_reviewer')
def new(author=alice,bundle=None):return Change('fixture-change',author,deepcopy(BASE if bundle is None else bundle))
def ready(c):
 assert not c.check(F)
 c.signoff(owner,'Fictional editorial signoff')
 return c
def two_reviews(c):
 c.review(r1,'approve','Fictional independent review one')
 c.review(r2,'approve','Fictional independent review two')
 return c
def deny(fn):
 try:fn()
 except Denied:return
 raise AssertionError('Expected rejection')
def test_owner_provisional():
 c=ready(new(owner));c.merge_simulated(owner,1);assert c.state=='merged-simulated' and not c.approvals
def test_public_merge_denied():
 c=ready(new());deny(lambda:c.merge_simulated(alice,1))
def test_moderator_merge_denied():
 c=ready(new());deny(lambda:c.merge_simulated(mod,1))
def test_no_validation():
 c=new();c.signoff(owner,'Synthetic');deny(lambda:c.merge_simulated(owner,1))
def test_failed_validation():
 b=deepcopy(BASE);b['entities'].append(deepcopy(b['entities'][0]));c=new(bundle=b)
 assert c.check(F);c.signoff(owner,'Synthetic');deny(lambda:c.merge_simulated(owner,1))
def test_no_owner_signoff():
 c=new();assert not c.check(F);deny(lambda:c.merge_simulated(owner,1))
def test_contributor_cannot_signoff():
 c=new();deny(lambda:c.signoff(alice,'Synthetic'))
def test_review_not_owner():
 c=ready(new());deny(lambda:c.merge_simulated(owner,2))
def test_self_review():
 c=new(r1);deny(lambda:c.review(r1,'approve','My own change'))
def test_volunteer_not_technical_reviewer():
 c=new();deny(lambda:c.review(vol,'approve','Feedback is not a qualifying review'))
def test_duplicate_review():
 c=new();c.review(r1,'approve','First');c.review(r1,'approve','Again');ready(c)
 deny(lambda:c.merge_simulated(owner,2))
def test_independent_reviews():
 c=ready(two_reviews(new()));c.merge_simulated(owner,2);assert c.state=='merged-simulated'
def test_revise_resets_all():
 c=ready(two_reviews(new()));b=deepcopy(BASE);b['entities'][4]['summary']='Synthetic revised wording'
 c.revise(alice,b)
 assert c.revision==2 and not c.approvals and c.owner_signoff_revision is None and not c.validation_passed
 deny(lambda:c.merge_simulated(owner,2))
 ready(c);deny(lambda:c.merge_simulated(owner,2))
 two_reviews(c);c.signoff(owner,'Reviewed revised proposal');c.merge_simulated(owner,2)
 assert c.state=='merged-simulated'
def test_review_objection_blocks():
 c=new();c.review(r1,'object','Synthetic substantive unresolved concern');c.review(r2,'approve','Synthetic positive view');ready(c)
 deny(lambda:c.merge_simulated(owner,2))
def test_withdraw():
 c=ready(new());c.withdraw(alice,'Synthetic withdrawal');deny(lambda:c.merge_simulated(owner,1));assert c.state=='withdrawn'
def test_reject():
 c=ready(new());c.reject(owner,'Synthetic rejected with reason');deny(lambda:c.merge_simulated(owner,1));assert c.state=='rejected'
def test_other_author_cannot_revise():
 c=new();deny(lambda:c.revise(bob,BASE))
def test_two_independent_contributions():
 b1=deepcopy(BASE);b1['entities'][4]['summary']='Fixture contribution A'
 b2=deepcopy(BASE);b2['entities'][5]['summary']='Fixture contribution B'
 a=ready(two_reviews(new(alice,b1)));b=ready(two_reviews(new(bob,b2)))
 a.merge_simulated(owner,2);b.merge_simulated(owner,2)
 assert a.author!=b.author and a.state==b.state=='merged-simulated'
def test_no_real_publication():
 c=ready(two_reviews(new()));c.merge_simulated(owner,2)
 assert 'FIXTURE_RELEASE' in {code for code,_ in c.release_gate(F)}
def test_non_fixture_rejected():
 b=deepcopy(BASE);b['fixture_only']=False;deny(lambda:new(bundle=b))
def test_signoff_invalidated_after_review():
 c=ready(new());c.review(r1,'approve','New reviewer input');deny(lambda:c.merge_simulated(owner,1))
def test_rejected_cannot_revise():
 c=new();c.reject(owner,'Synthetic rejection');deny(lambda:c.revise(alice,BASE))
TESTS=[(name,fn) for name,fn in sorted(globals().copy().items()) if name.startswith('test_') and callable(fn)]
failures=0
for name,fn in TESTS:
 try:
  fn();print('PASS | '+name.removeprefix('test_').replace('_',' '))
 except Exception as e:
  failures+=1;print('FAIL | '+name+': '+str(e))
print(f'\n{len(TESTS)-failures}/{len(TESTS)} simulated review cases passed')
raise SystemExit(bool(failures))
