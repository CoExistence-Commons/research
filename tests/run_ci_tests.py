"""Test native Actions preparation and initial full-inventory registration checks in fictional Git histories."""
from copy import deepcopy
import json
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from run_production_tests import git,commit,proposed,model,Q,patch,put,LEDGER,METHOD,PUB,BODY,FIX,TOP
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import check_repository as checker
from check_repository import (CORE,PREPARATION_FILES,PILOT_ADDITIONS,PILOT_FILES,PILOT_GUIDANCE,
                              check_pr,check_binding,check_snapshot,check_main_snapshot,tree_id)
from storage_paths import entity_path, publication_paths, PREFIXES, activation_path
from id_allocator import empty_ledger,plan_allocations
from validate_production import validate_structure
from load_canonical import LoadError

passed=0
def check(label,fn,code=None):
    global passed
    try:fn()
    except LoadError as exc:
        assert exc.code==code,(label,exc.code,code)
    else:assert code is None,(label,"unexpected acceptance")
    passed+=1
    print("PASS | "+label,flush=True)

def seed(repo,expanded=False):
    repo.mkdir()
    git(repo,"init","-b","main")
    git(repo,"config","user.name","Fictional Test")
    git(repo,"config","user.email","ci-fictional@example.invalid")
    git(repo,"config","commit.gpgsign","false")
    for rel in (PREPARATION_FILES if expanded else CORE):
        dest=repo/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/rel,dest)
    if not expanded:(repo/".github/workflows/coex-bootstrap.yml").write_text("name: Fictional historical bootstrap\n")
    b=commit(repo)
    git(repo,"update-ref","refs/remotes/origin/main",b)
    git(repo,"switch","-c","candidate")
    return b

def overlay(repo):
    for rel in PREPARATION_FILES-CORE|{".github/workflows/coex-bootstrap.yml"}:
        dest=repo/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/rel,dest)

def merge(repo,b,h,tree=None,parents=None):
    a,b2=parents or (b,h)
    return git(repo,"commit-tree",tree or tree_id(repo,h),"-p",a,"-p",b2,"-m","Fictional test merge")

def run(label,*,expanded=False,mutator=None,data=False,code=None,adjust=None):
    with tempfile.TemporaryDirectory() as tmp:
        repo=Path(tmp)/"repo";b=seed(repo,expanded)
        if not expanded:overlay(repo)
        if data:proposed(repo)
        if mutator:mutator(repo)
        h=commit(repo);m=merge(repo,b,h)
        if adjust:b,h,m=adjust(repo,b,h,m)
        before=git(repo,"show-ref")
        check(label,lambda:check_pr(repo,b,h,m),code)
        assert git(repo,"show-ref")==before

run("Original bootstrap to exact technical overlay")
run("Technical PR from expanded preparation base",expanded=True,mutator=lambda r:(r/"VALIDATION.md").write_text("Reviewed fictional documentation change\n"))
run("Unexpected tracked extra file",mutator=lambda r:(r/"raw-export.xml").write_text("FICTIONAL forbidden file"),code="TRACKED_SCOPE")
run("Missing core licence file",mutator=lambda r:(r/"LICENSE.md").unlink(),code="TRACKED_SCOPE")
run("Existing bootstrap files preserved",mutator=lambda r:(r/"README.md").write_text("[Licence](LICENSE.md)\nFictional change"),code="BOOTSTRAP_CHANGED")
run("Placeholder cannot become research content",mutator=lambda r:(r/"registry/questions/README.md").write_text("FICTIONAL unexpected material"),code="CANONICAL_PLACEHOLDER")
run("Initial technical installation cannot carry research",data=True,code="TECHNICAL_ONLY")
run("Valid but off-scope fictional production-formatted candidate still blocked",expanded=True,data=True,code="PILOT_SCOPE")
run("Malformed fictional production-formatted candidate rejected by existing validator",expanded=True,data=True,mutator=lambda r:patch(r,Q,lambda x:x.update(parent_id="COEX-T9999")),code="BAD_PARENT")
run("Mixed technical/data change rejected",expanded=True,data=True,mutator=lambda r:(r/"VALIDATION.md").write_text("Unrelated change"),code="PROTECTED_PATH")
run("Stale fetched main rejected",adjust=lambda r,b,h,m:(git(r,"update-ref","refs/remotes/origin/main",h) and (b,h,m)) or (b,h,m),code="STALE_MAIN")
run("Reversed merge parents rejected",adjust=lambda r,b,h,m:(b,h,merge(r,b,h,parents=(h,b))),code="MERGE_PARENTS")
run("Altered merge tree rejected",adjust=lambda r,b,h,m:(b,h,merge(r,b,h,tree=tree_id(r,b))),code="MERGE_TREE")
run("Head-only result rejected",adjust=lambda r,b,h,m:(b,h,h),code="MERGE_PARENTS")
def extra(r,b,h,m):
    h2=commit(r)
    return b,h2,merge(r,b,h2)
run("Multiple proposal commits rejected",adjust=extra,code="CANDIDATE_PARENT")
with tempfile.TemporaryDirectory() as tmp:
    repo=Path(tmp)/"repo";b=seed(repo,True)
    check("Unpopulated committed preparation snapshot accepted",lambda:check_snapshot(repo,b))
    proposed(repo);h=commit(repo)
    check("Separate technical validation works without fabricating owner approval",lambda:validate_structure(repo,b,h,main_ref="refs/remotes/origin/main"))
    check("Main snapshot with registered data cannot pass preparation checks",lambda:check_snapshot(repo,h),"TRACKED_SCOPE")
print(f"{passed}/{passed} native workflow preparation cases passed.")
prior=passed

# Fast reduced-shape cases below exercise the same functions and path rules.
# Alter constants in this private test process only, NOT in the CLI or workflow.
# The original production constants are restored before the real full-scale
# native CLI checks. No runtime configuration can loosen the actual policy.
actual_counts=checker.PILOT_COUNTS
actual_additions=checker.PILOT_ADDITIONS
actual_files=checker.PILOT_FILES
assert actual_counts=={"collection":1,"section":17,"subtopic":325,"research_question":8578}
assert len(actual_additions)==8924 and len(actual_files)==8972
small_counts={"collection":1,"section":8,"subtopic":8,"research_question":9}
PILOT_ADDITIONS={entity_path(k,f"COEX-{PREFIXES[k]}{n:04d}").as_posix()
                 for k,count in small_counts.items() for n in range(1,count+1)}|{LEDGER,METHOD.as_posix(),PILOT_GUIDANCE}
checker.PILOT_COUNTS=small_counts
checker.PILOT_ADDITIONS=PILOT_ADDITIONS
checker.PILOT_FILES=PREPARATION_FILES|PILOT_ADDITIONS

# Complete matching-scope fictional data. No actual research or external writes.
def full_pilot(repo,question_count=9,section_count=8,topic_count=8):
    proposed(repo,with_prose=False)
    types={r["type"]:r for r in model()}
    records=[]
    def make(kind,n,parent=None,order=1,legacy=None):
        r=deepcopy(types[kind])
        prefix={"collection":"P","section":"S","subtopic":"T","research_question":"Q"}[kind]
        identifier=f"COEX-{prefix}{n:04d}"
        r.update(id=identifier,title=f"FICTIONAL {kind} {n}",order=order,
                 provenance=[{"kind":"editorial","locator":"FICTIONAL-TEST:"+identifier}])
        if parent:r["parent_id"]=parent
        if kind in ("section","subtopic"):
            r["legacy_refs"]=[
                {"system":"wordpress","kind":"post_id","value":str(n+(100 if kind=="section" else 200))},
                {"system":"wordpress","kind":"url","value":f"https://fixture.invalid/{kind}/{n}/"},
                {"system":"historic_number","kind":"display_number","value":legacy}]
        if kind=="research_question":
            r.update(public_path=f"/research/{identifier}/",summary="What does this fictional test ask?",
                     legacy_refs=[{"system":"historic_number","kind":"display_number","value":legacy}])
        records.append(r)
    make("collection",1)
    for n in range(1,section_count+1):
        make("section",n,"COEX-P0001",n,str(n))
    topic_labels={}
    for n in range(1,topic_count+1):
        parent=(n-1)%section_count+1
        order=(n-1)//section_count+1
        label=f"{parent}.{order}"
        topic_labels[n]=label
        make("subtopic",n,f"COEX-S{parent:04d}",order,label)
    for n in range(1,question_count+1):
        parent=(n-1)%topic_count+1
        order=(n-1)//topic_count+1
        make("research_question",n,f"COEX-T{parent:04d}",order,f"{topic_labels[parent]}.{order}")
    ledger=plan_allocations(empty_ledger(),[{"kind":r["type"],"origin":r["provenance"][0]} for r in records])
    assert set(ledger["assigned_ids"])=={r["id"] for r in records}
    put(repo,LEDGER,ledger["candidate"])
    for r in records:put(repo,entity_path(r["type"],r["id"]),r)
    guide=repo/PILOT_GUIDANCE
    guide.parent.mkdir(parents=True,exist_ok=True)
    guide.write_text("# FICTIONAL methodology guidance\nNo actual CoEx methodology.\n")

def pilot_case(label,*,mutate=None,count=9,code=None,adjust=None):
    with tempfile.TemporaryDirectory() as tmp:
        repo=Path(tmp)/"repo";b=seed(repo,True);full_pilot(repo,count)
        if mutate:mutate(repo)
        h=commit(repo);m=merge(repo,b,h)
        if adjust:b,h,m=adjust(repo,b,h,m)
        before=git(repo,"show-ref")
        check(label,lambda:check_pr(repo,b,h,m),code)
        assert git(repo,"show-ref")==before

pilot_case("Exact limited initial pilot accepted")
pilot_case("Eight questions rejected",count=8,code="PILOT_SCOPE")
pilot_case("Ten questions rejected",count=10,code="PILOT_SCOPE")
pilot_case("Missing methodology guidance rejected",mutate=lambda r:(r/PILOT_GUIDANCE).unlink(),code="PILOT_SCOPE")
pilot_case("Missing governing question rejected",mutate=lambda r:patch(r,Q,lambda q:q.pop("summary")),code="PILOT_QUESTION")
q2=entity_path("research_question","COEX-Q0002")
t2=entity_path("subtopic","COEX-T0002")
pilot_case("Selected section with no topic rejected",
           mutate=lambda r:patch(r,t2,lambda t:t.update(parent_id="COEX-S0001",order=2)),code="PILOT_HIERARCHY")
pilot_case("Selected topic with no question rejected",
           mutate=lambda r:patch(r,q2,lambda q:q.update(parent_id="COEX-T0001",order=3)),code="PILOT_HIERARCHY")
pilot_case("Question activation rejected independently of scope",
           mutate=lambda r:patch(r,Q,lambda q:q.update(lifecycle="active",discussion=deepcopy(next(x for x in json.loads((ROOT/"tests/fixtures/valid-bundle.json").read_text())["entities"] if x.get("discussion"))["discussion"]))),code="PLANNED_ONLY")
pilot_case("Published record rejected",mutate=lambda r:patch(r,Q,lambda q:q.update(publication_state="published")),code="UNPUBLISHED_PARENT")
pilot_case("Missing historical question number rejected",mutate=lambda r:patch(r,Q,lambda q:q.pop("legacy_refs")),code="PILOT_LEGACY")
pilot_case("Duplicate historical question number rejected",
           mutate=lambda r:patch(r,q2,lambda q:q.update(legacy_refs=[{"system":"historic_number","kind":"display_number","value":"1.1.1"}])),code="PILOT_LEGACY")
pilot_case("Invented individual question WordPress URL rejected",
           mutate=lambda r:patch(r,Q,lambda q:q["legacy_refs"].append({"system":"wordpress","kind":"url","value":"https://fixture.invalid/not-an-existing-post/"})),code="PILOT_LEGACY")
pilot_case("Missing legacy parent metadata rejected",mutate=lambda r:patch(r,t2,lambda t:t.pop("legacy_refs")),code="PILOT_LEGACY")
pilot_case("Historical topic number inconsistent with parent rejected",
           mutate=lambda r:patch(r,t2,lambda t:next(x for x in t["legacy_refs"] if x["system"]=="historic_number").update(value="1.99")),code="PILOT_LEGACY")
pilot_case("Historical question number inconsistent with parent rejected",
           mutate=lambda r:patch(r,q2,lambda q:next(x for x in q["legacy_refs"] if x["system"]=="historic_number").update(value="1.1.99")),code="PILOT_LEGACY")
pilot_case("Lettered historical question with gap is preserved",
           mutate=lambda r:patch(r,q2,lambda q:next(x for x in q["legacy_refs"] if x["system"]=="historic_number").update(value="2.1.P02")))
def add_approved_prose(repo):
    pub=deepcopy(FIX["publications"][0])
    pub.update(entity_id="COEX-T0001",kind="content",body_path=BODY.as_posix(),
               publication_state="approved",provenance=[{"kind":"editorial","locator":"FICTIONAL-TEST:content"}])
    pub.pop("published_at",None)
    put(repo,PUB,pub)
    (repo/BODY).write_text("FICTIONAL approved topic prose")
    patch(repo,TOP,lambda t:t.update(content_path=BODY.as_posix()))
pilot_case("Even approved topic prose outside metadata-only scope rejected",mutate=add_approved_prose,code="PILOT_SCOPE")
pilot_case("Pending question rights rejected",mutate=lambda r:patch(r,Q,lambda q:q["rights"].update(clearance="pending",license=None)),code="SCHEMA")
pilot_case("Fixture marker rejected",mutate=lambda r:put(r,"fixture-only.json",{"fixture_only":True}),code="FIXTURE_RELEASE")
pilot_case("Raw export rejected",mutate=lambda r:(r/"raw-export.xml").write_text("FICTIONAL forbidden file"),code="PROTECTED_PATH")
pilot_case("Mixed documentation and pilot data rejected",mutate=lambda r:(r/"VALIDATION.md").write_text("FICTIONAL unrelated change"),code="PROTECTED_PATH")
pilot_case("Mixed workflow and pilot data rejected",mutate=lambda r:(r/".github/workflows/coex-bootstrap.yml").write_text("FICTIONAL unrelated change"),code="PROTECTED_PATH")
def change_version(repo):
    record=json.loads((repo/METHOD).read_text())
    record["version"]="0.12"
    (repo/METHOD).unlink()
    put(repo,"methodology/versions/0.12.json",record)
    (repo/PILOT_GUIDANCE).rename(repo/"methodology/guidance/research-methodology-v0.12.md")
pilot_case("Different methodology version rejected",mutate=change_version,code="PILOT_SCOPE")
pilot_case("Stale revision rejected for exact first pilot",
           adjust=lambda r,b,h,m:(git(r,"update-ref","refs/remotes/origin/main",h) and (b,h,m)) or (b,h,m),code="STALE_MAIN")
pilot_case("First pilot merge with wrong tree rejected",adjust=lambda r,b,h,m:(b,h,merge(r,b,h,tree=tree_id(r,b))),code="MERGE_TREE")

def accepted_pilot(repo):
    b=seed(repo,True);full_pilot(repo);h=commit(repo)
    m=merge(repo,b,h)
    check_pr(repo,b,h,m)
    git(repo,"switch","main")
    git(repo,"merge","--no-ff","-m","FICTIONAL accepted initial pilot","candidate")
    a=git(repo,"rev-parse","main")
    check_binding(repo,b,h,a)
    git(repo,"update-ref","refs/remotes/origin/main",a)
    return b,h,a

with tempfile.TemporaryDirectory() as tmp:
    repo=Path(tmp)/"repo";b,h,a=accepted_pilot(repo)
    check("Reduced-shape populated normal merge validates exact 77-file test state",lambda:check_main_snapshot(repo,a))
    check("Head-only populated snapshot refused",lambda:check_main_snapshot(repo,h),"MERGE_PARENTS")
    check("Populated main with reversed merge ancestry rejected",lambda:check_main_snapshot(repo,merge(repo,b,h,tree=tree_id(repo,h),parents=(h,b))),"CANDIDATE_PARENT")
    # Committed objects, not mutable checkout.
    (repo/Q).write_text("FICTIONAL uncommitted corruption")
    check("Main validation ignores mutable checkout alteration",lambda:check_main_snapshot(repo,a))

def after_registration(label,mutate,code=None,*,verify_main=False):
    with tempfile.TemporaryDirectory() as tmp:
        repo=Path(tmp)/"repo";_,_,a=accepted_pilot(repo)
        git(repo,"switch","-c","post-registration")
        mutate(repo);h=commit(repo);m=merge(repo,a,h)
        before=git(repo,"show-ref")
        check(label,lambda:check_pr(repo,a,h,m),code)
        if verify_main:
            check(label+" — independent main verification",lambda:check_main_snapshot(repo,m),code)
        assert git(repo,"show-ref")==before

after_registration("Separate technical PR retains all accepted pilot data",
                   lambda r:(r/"VALIDATION.md").write_text("FICTIONAL reviewed documentation update"),verify_main=True)
after_registration("Second research write with same file count rejected",
                   lambda r:patch(r,Q,lambda q:q.update(title="FICTIONAL changed inquiry")),code="PILOT_FROZEN",verify_main=True)
after_registration("Altered methodology guidance rejected",
                   lambda r:(r/PILOT_GUIDANCE).write_text("FICTIONAL changed guidance"),code="PILOT_FROZEN",verify_main=True)
after_registration("Deletion rejected",lambda r:(r/Q).unlink(),code="PILOT_FROZEN")
after_registration("Unrelated file addition rejected",lambda r:(r/"extra.txt").write_text("FICTIONAL extra"),code="PILOT_FROZEN")
def remove_pilot(repo):
    for name in PILOT_ADDITIONS:(repo/name).unlink()
after_registration("Whole-pilot rollback rejected even when preparation file count restored",
                   remove_pilot,code="PILOT_FROZEN",verify_main=True)
# Fictional editorial records using distinct context and scenario revisions.
# No actual research, approval, source data or draft workspace is included.
def add_editorial(repo,ident="COEX-Q0001",kind="scenario",version=1,mutate=None,body_override=None):
    group={"S":"section","T":"subtopic","Q":"research_question"}[ident.split("-")[1][0]]
    entity=repo/entity_path(group,ident)
    entity_hash=hashlib.sha256(entity.read_bytes()).hexdigest() if entity.exists() else "0"*64
    meta,body=publication_paths(ident,kind,version)
    text=("## Governing philosophical question\n\nWhat does this fictional context ask?\n\n## Description\n\nFictional introduction for validator tests only.\n"
          if kind=="context" else "Fictional illustrative scenario for validator tests only.\n")
    if body_override is not None:text=body_override
    record={"schema_version":"1.0","entity_id":ident,"kind":kind,"version":version,
            "previous_version":version-1 or None,"publication_state":"approved",
            "body_path":body.as_posix(),"created_at":"2026-01-01T00:00:00Z","approved_at":"2026-01-01T01:00:00Z",
            "approved_by":"FICTIONAL test reviewer","attribution":[{"name":"FICTIONAL test author","role":"author"}],
            "rights":{"clearance":"cleared","license":"CC-BY-NC-SA-4.0","scope":"original_record"},
            "provenance":[{"kind":"editorial","locator":"FICTIONAL-TEST:"+ident,"sha256":entity_hash}],
            "change_note":"FICTIONAL test only","body_sha256":hashlib.sha256(text.encode()).hexdigest(),
            "source_entity_sha256":entity_hash}
    if kind=="scenario":record["fictional"]=True
    if mutate:mutate(record)
    put(repo,meta,record)
    (repo/body).write_text(text,encoding="utf-8")
    return meta,body

after_registration("Independent reviewed context pair accepted",
                   lambda r:add_editorial(r,"COEX-S0001","context"),verify_main=True)
after_registration("Independent fictional scenario pair accepted",
                   lambda r:add_editorial(r),verify_main=True)
after_registration("Context and scenario batch accepted",
                   lambda r:(add_editorial(r,"COEX-T0001","context"),add_editorial(r)),verify_main=True)
after_registration("Scenario unknown ID blocked",lambda r:add_editorial(r,"COEX-Q9999"),"UNKNOWN_PUBLICATION_ENTITY")
after_registration("Scenario non-fictional blocked",lambda r:add_editorial(r,mutate=lambda x:x.update(fictional=False)),"SCHEMA")
after_registration("Scenario pending rights blocked",lambda r:add_editorial(r,mutate=lambda x:x["rights"].update(clearance="pending")),"SCHEMA")
after_registration("Scenario metadata-only clearance blocked",lambda r:add_editorial(r,mutate=lambda x:x["rights"].update(scope="metadata_only")),"SCHEMA")
after_registration("Published scenario blocked",lambda r:add_editorial(r,mutate=lambda x:x.update(publication_state="published")),"SCHEMA")
after_registration("Scenario incorrect registered entity hash blocked",lambda r:add_editorial(r,mutate=lambda x:x.update(source_entity_sha256="0"*64)),"EDITORIAL_ENTITY_HASH")
after_registration("Scenario incorrect body digest blocked",lambda r:add_editorial(r,mutate=lambda x:x.update(body_sha256="0"*64)),"EDITORIAL_BODY_HASH")
after_registration("Scenario source without fingerprint blocked",lambda r:add_editorial(r,mutate=lambda x:x["provenance"][0].pop("sha256")),"EDITORIAL_PROVENANCE")
after_registration("Scenario not an original editorial illustration blocked",lambda r:add_editorial(r,mutate=lambda x:x["provenance"][0].update(kind="external_reference")),"EDITORIAL_PROVENANCE")
after_registration("Raw HTML in scenario blocked",lambda r:add_editorial(r,body_override="<script>FICTIONAL</script>\n"),"EDITORIAL_BODY")
after_registration("Link in scenario blocked",lambda r:add_editorial(r,body_override="FICTIONAL [link](other)\n"),"EDITORIAL_BODY")
after_registration("Context without two labelled sections blocked",lambda r:add_editorial(r,"COEX-T0001","context",body_override="FICTIONAL incomplete context\n"),"EDITORIAL_BODY")
after_registration("Context lacking governing question blocked",lambda r:add_editorial(r,"COEX-T0001","context",body_override="## Governing philosophical question\n\nFICTIONAL statement.\n\n## Description\n\nFICTIONAL text.\n"),"EDITORIAL_BODY")
after_registration("Orphaned metadata blocked",lambda r:(r/add_editorial(r)[1]).unlink(),"EDITORIAL_PAIR")
after_registration("Orphaned body blocked",lambda r:(r/add_editorial(r)[0]).unlink(),"EDITORIAL_PAIR")
after_registration("Version gap blocked",lambda r:add_editorial(r,version=2),"VERSION_GAP")
after_registration("Editorial pair with unrelated code modification blocked",
                   lambda r:(add_editorial(r),(r/"VALIDATION.md").write_text("FICTIONAL modification")),"EDITORIAL_MIXED_CHANGE")
after_registration("Editorial pair with changed governing question blocked",
                   lambda r:(add_editorial(r),patch(r,Q,lambda x:x.update(summary="FICTIONAL changed wording"))),"PILOT_FROZEN")
after_registration("Editorial pair with opening or synthesis blocked",
                   lambda r:(add_editorial(r),add_approved_prose(r)),"PILOT_FROZEN")
after_registration("Malformed range path blocked",
                   lambda r:(lambda paths:(r/paths[0]).rename((r/paths[0]).with_name("scenario-v0001.json")))(add_editorial(r)),"PILOT_FROZEN")

with tempfile.TemporaryDirectory() as tmp:
    r=Path(tmp)/"repo";_,_,a=accepted_pilot(r)
    git(r,"switch","-c","editorial-first");m1,b1=add_editorial(r)
    h=commit(r);m=merge(r,a,h);check("Initial scenario revision is valid",lambda:check_pr(r,a,h,m))
    git(r,"switch","main");git(r,"merge","--no-ff","-m","FICTIONAL accepted scenario","editorial-first");a1=git(r,"rev-parse","main")
    git(r,"update-ref","refs/remotes/origin/main",a1)
    check("Accepted context and scenario main verifies from exact parents",lambda:check_main_snapshot(r,a1))
    git(r,"switch","-c","editorial-second");add_editorial(r,version=2)
    h=commit(r);m=merge(r,a1,h)
    check("Second scenario revision can append without changing first",lambda:check_pr(r,a1,h,m))
    check("Second scenario revision main verifies independently",lambda:check_main_snapshot(r,m))
    (r/b1).write_text("FICTIONAL rewritten history\n");h=commit(r);m=merge(r,a1,h)
    # Bind a single direct-child malicious proposal to the accepted first revision.
    bad=git(r,"commit-tree",tree_id(r,h),"-p",a1,"-m","FICTIONAL alteration")
    m=merge(r,a1,bad)
    check("Earlier scenario body cannot be rewritten",lambda:check_pr(r,a1,bad,m),"PILOT_FROZEN")
    git(r,"checkout","--detach",a1);(r/b1).unlink();(r/m1).unlink()
    bad=commit(r);m=merge(r,a1,bad)
    check("Accepted scenario pair cannot be deleted",lambda:check_pr(r,a1,bad,m),"PILOT_FROZEN")
    git(r,"checkout","--detach",a1);(r/"VALIDATION.md").write_text("FICTIONAL follow-up technical update\n")
    h=commit(r);m=merge(r,a1,h)
    check("Technical update may preserve registered editorial history",lambda:check_pr(r,a1,h,m))

# First-activation overlays are separate from the immutable question/edition.
# These offline fictional attestations do not refer to actual Discussions.
def add_activation(repo,ident="COEX-Q0001",number=101,node=None,mutate=None):
    question=repo/entity_path("research_question",ident)
    q=json.loads(question.read_text())
    topic=json.loads((repo/entity_path("subtopic",q["parent_id"])).read_text())
    section=json.loads((repo/entity_path("section",topic["parent_id"])).read_text())
    record={"schema_version":"1.0","entity_id":ident,"version":1,"event":"activate",
        "source_entity_sha256":hashlib.sha256(question.read_bytes()).hexdigest(),
        "opening_sha256":hashlib.sha256(b"FICTIONAL opening; no remote post").hexdigest(),
        "discussion_verified_at":"2026-01-01T00:00:00Z",
        "approved_at":"2026-01-01T01:00:00Z","approved_by":"FICTIONAL reviewer",
        "discussion":{"repository":"CoExistence-Commons/research","number":number,
            "node_id":node or f"FictionalNode_{number}",
            "url":f"https://github.com/CoExistence-Commons/research/discussions/{number}",
            "title":f"[{ident}] {q['title']}","category":section["title"]}}
    if mutate:mutate(record)
    name=activation_path(ident)
    put(repo,name,record)
    return name

after_registration("First activation overlay accepted independently",
                   add_activation,verify_main=True)
after_registration("Batch activation accepted without altering the inventory",
                   lambda r:(add_activation(r),add_activation(r,"COEX-Q0002",102)),verify_main=True)
after_registration("Activation cannot mix with scenario publication",
                   lambda r:(add_activation(r),add_editorial(r)),code="ACTIVATION_MIXED_CHANGE")
after_registration("Activation cannot mix with technical changes",
                   lambda r:(add_activation(r),(r/"VALIDATION.md").write_text("FICTIONAL unrelated change")),code="ACTIVATION_MIXED_CHANGE")
after_registration("Activation cannot rewrite original governing question",
                   lambda r:(add_activation(r),patch(r,Q,lambda q:q.update(summary="FICTIONAL changed?"))),code="PILOT_FROZEN")
after_registration("Duplicate Discussion number blocked",
                   lambda r:(add_activation(r),add_activation(r,"COEX-Q0002")),code="ACTIVATION_DUPLICATE")
after_registration("Duplicate Discussion node blocked",
                   lambda r:(add_activation(r),add_activation(r,"COEX-Q0002",102,node="FictionalNode_101")),code="ACTIVATION_DUPLICATE")
for field,value,code in [
    ("version",True,"ACTIVATION_EVENT"),("event","publish","ACTIVATION_EVENT"),
    ("entity_id","COEX-Q0002","ACTIVATION_PATH"),("entity_id",[], "ACTIVATION_PATH"),
    ("source_entity_sha256","0"*64,"ACTIVATION_ENTITY_HASH"),
    ("opening_sha256","bad","ACTIVATION_OPENING_HASH"),("approved_by","", "ACTIVATION_APPROVER"),
    ("approved_at","2025-01-01T00:00:00Z","ACTIVATION_DATE"),
    ("discussion_verified_at","2026-02-31T00:00:00Z","ACTIVATION_DATE"),
    ("extra","FICTIONAL forbidden","ACTIVATION_FIELDS")]:
    after_registration("Invalid activation field rejected: "+field,
        lambda r,f=field,v=value:add_activation(r,mutate=lambda a:a.update({f:v})),code=code)
for field,value,code in [
    ("number",True,"ACTIVATION_DISCUSSION"),("url","https://fixture.invalid/discussions/101","ACTIVATION_DISCUSSION"),
    ("repository","Other/research","ACTIVATION_DISCUSSION"),("node_id","a b","ACTIVATION_DISCUSSION"),
    ("title","FICTIONAL wrong question","ACTIVATION_TITLE"),("category","FICTIONAL wrong section","ACTIVATION_CATEGORY")]:
    after_registration("Invalid Discussion binding rejected: "+field,
        lambda r,f=field,v=value:add_activation(r,mutate=lambda a:a["discussion"].update({f:v})),code=code)
after_registration("Wrong activation path rejected",
    lambda r:(lambda a:(r/a).rename((r/a).with_name("activation-v002.json")))(add_activation(r)),code="PILOT_FROZEN")
def unknown_activation(r):
    a=add_activation(r)
    x=json.loads((r/a).read_text()); x["entity_id"]="COEX-Q9999"
    (r/a).unlink(); put(r,activation_path("COEX-Q9999"),x)
after_registration("Unregistered activation target rejected",unknown_activation,code="ACTIVATION_TARGET")

with tempfile.TemporaryDirectory() as tmp:
    r=Path(tmp)/"repo";_,_,a=accepted_pilot(r)
    git(r,"switch","-c","scenario-first");add_editorial(r);h=commit(r)
    git(r,"switch","main");git(r,"merge","--no-ff","-m","FICTIONAL approved scenario","scenario-first")
    a=git(r,"rev-parse","HEAD");git(r,"update-ref","refs/remotes/origin/main",a)
    git(r,"switch","-c","activation-first");n=add_activation(r);h=commit(r);m=merge(r,a,h)
    check("Activation preserves an existing scenario fingerprint",lambda:check_pr(r,a,h,m))
    check("General registration validator cannot register activation",lambda:validate_structure(r,a,h,main_ref="refs/remotes/origin/main"),"ACTIVATION_SEPARATE_GATE")
    git(r,"switch","main");git(r,"merge","--no-ff","-m","FICTIONAL approved activation","activation-first")
    a=git(r,"rev-parse","HEAD");git(r,"update-ref","refs/remotes/origin/main",a)
    check("Independent main check after activation",lambda:check_main_snapshot(r,a))
    git(r,"switch","-c","scenario-after");add_editorial(r,version=2);h=commit(r);m=merge(r,a,h)
    check("Later scenario revision still passes after activation",lambda:check_pr(r,a,h,m))
    check("General editorial structure validation still passes after activation",lambda:validate_structure(r,a,h,main_ref="refs/remotes/origin/main"))
    git(r,"checkout","--detach",a);patch(r,n,lambda x:x.update(approved_by="FICTIONAL different reviewer"))
    h=commit(r);m=merge(r,a,h)
    check("Activation history cannot be overwritten",lambda:check_pr(r,a,h,m),"PILOT_FROZEN")
    git(r,"checkout","--detach",a);(r/n).unlink();h=commit(r);m=merge(r,a,h)
    check("Activation history cannot be deleted",lambda:check_pr(r,a,h,m),"PILOT_FROZEN")


# Discussion forms are technical paths, not canonical or editorial history.
# Fictional form bytes only; no live GitHub Discussions are created.
FORM = sorted(checker.DISCUSSION_FORMS)[0]
FORM_BODY = "body:\n  - type: textarea\n    attributes:\n      label: Fictional test\n"

def put_form(repo,name=FORM,body=FORM_BODY):
    path=repo/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(body)
    return path

def all_forms(repo):
    assert len(checker.DISCUSSION_FORMS)==4
    for name in checker.DISCUSSION_FORMS:put_form(repo,name)

after_registration("Four approved Discussion form paths accepted as a technical batch",
                   all_forms,verify_main=True)
after_registration("Unapproved Discussion form rejected",
                   lambda r:put_form(r,".github/DISCUSSION_TEMPLATE/unapproved.yml"),code="PILOT_FROZEN")
after_registration("Other .github path rejected",
                   lambda r:put_form(r,".github/ISSUE_TEMPLATE/unapproved.yml"),code="PILOT_FROZEN")
after_registration("Empty Discussion form rejected",lambda r:put_form(r,body=""),code="EMPTY_FILE")
after_registration("Blank Discussion form rejected",lambda r:put_form(r,body="  \n"),code="EMPTY_FILE")
after_registration("Oversize Discussion form rejected",lambda r:put_form(r,body="x"*32769),code="DISCUSSION_FORM_SIZE")
after_registration("Non-UTF-8 Discussion form rejected",lambda r:put_form(r).write_bytes(b"\xff"),code="DISCUSSION_FORM_ENCODING")
after_registration("Executable Discussion form rejected",lambda r:put_form(r).chmod(0o755),code="TREE_MODE")
after_registration("Discussion form and other technical change cannot mix",
                   lambda r:(put_form(r),(r/"VALIDATION.md").write_text("FICTIONAL unrelated technical edit")),code="DISCUSSION_FORM_MIXED_CHANGE")
after_registration("Discussion form and original question rewrite cannot mix",
                   lambda r:(put_form(r),patch(r,Q,lambda x:x.update(title="FICTIONAL changed inquiry"))),code="PILOT_FROZEN")
after_registration("Discussion form and editorial addition cannot mix",
                   lambda r:(put_form(r),add_editorial(r)),code="EDITORIAL_MIXED_CHANGE")
after_registration("Discussion form and activation cannot mix",
                   lambda r:(put_form(r),add_activation(r)),code="ACTIVATION_MIXED_CHANGE")

with tempfile.TemporaryDirectory() as tmp:
    r=Path(tmp)/"repo";_,_,a=accepted_pilot(r)
    git(r,"switch","-c","discussion-forms");all_forms(r);h=commit(r)
    git(r,"switch","main");git(r,"merge","--no-ff","-m","FICTIONAL approved forms","discussion-forms")
    a=git(r,"rev-parse","HEAD");git(r,"update-ref","refs/remotes/origin/main",a)
    check("Main with four Discussion forms independently validates",lambda:check_main_snapshot(r,a))
    git(r,"switch","-c","scenario-with-forms");add_editorial(r);h=commit(r);m=merge(r,a,h)
    check("Editorial batch preserves existing Discussion forms",lambda:check_pr(r,a,h,m))
    check("General editorial validator preserves existing forms",lambda:validate_structure(r,a,h,main_ref="refs/remotes/origin/main"))
    git(r,"checkout","--detach",a);add_activation(r);h=commit(r);m=merge(r,a,h)
    check("Activation batch preserves existing Discussion forms",lambda:check_pr(r,a,h,m))
    git(r,"checkout","--detach",a);put_form(r,body=FORM_BODY+"# Fictional edit\n");h=commit(r);m=merge(r,a,h)
    check("Separate technical revision of a Discussion form accepted",lambda:check_pr(r,a,h,m))
    git(r,"checkout","--detach",a);(r/FORM).unlink();h=commit(r);m=merge(r,a,h)
    check("Separate technical removal of a Discussion form accepted",lambda:check_pr(r,a,h,m))
    git(r,"checkout","--detach",a);add_editorial(r);(r/FORM).unlink();h=commit(r);m=merge(r,a,h)
    check("Editorial batch cannot remove a Discussion form",lambda:check_pr(r,a,h,m),"EDITORIAL_MIXED_CHANGE")
    git(r,"checkout","--detach",a);add_activation(r);put_form(r,body=FORM_BODY+"# Fictional edit\n");h=commit(r);m=merge(r,a,h)
    check("Activation batch cannot edit a Discussion form",lambda:check_pr(r,a,h,m),"ACTIVATION_MIXED_CHANGE")


def check_cli(repo,args,expected=None):
    cmd=[sys.executable,"-B",str(ROOT/"scripts/check_repository.py"),"--repo",str(repo),*args]
    result=subprocess.run(cmd,capture_output=True,text=True)
    if expected:
        assert result.returncode==1 and f"FAIL — {expected}" in result.stdout,(result.stdout,result.stderr)
    else:
        assert result.returncode==0 and "PASS — repository checks" in result.stdout,(result.stdout,result.stderr)

checker.PILOT_COUNTS=actual_counts
checker.PILOT_ADDITIONS=actual_additions
checker.PILOT_FILES=actual_files
with tempfile.TemporaryDirectory() as tmp:
    repo=Path(tmp)/"repo";b=seed(repo,True);full_pilot(repo,8578,17,325);h=commit(repo);m=merge(repo,b,h)
    assert len(git(repo,"ls-tree","-r","--name-only",h).splitlines())==8972
    args=["--base",b,"--head",h,"--merge",m]
    check("Native CLI refuses wrong checkout for first-pilot PR",lambda:check_cli(repo,args,"WRONG_CHECKOUT"))
    git(repo,"checkout","--detach",m)
    check("Native CLI passes exact 8,921-record full-inventory test-merge checkout",lambda:check_cli(repo,args))
    git(repo,"switch","main")
    git(repo,"merge","--no-ff","-m","FICTIONAL accepted pilot","candidate")
    accepted=git(repo,"rev-parse","HEAD")
    check("Native CLI validates full 8,972-file populated main checkout",lambda:check_cli(repo,["--snapshot",accepted]))
    git(repo,"update-ref","refs/remotes/origin/main",accepted)
    git(repo,"switch","-c","full-editorial-batch")
    for prefix,total in (("S",17),("T",325),("Q",17)):
        for n in range(1,total+1):
            add_editorial(repo,f"COEX-{prefix}{n:04d}","scenario" if prefix=="Q" else "context")
    head=commit(repo);tested=merge(repo,accepted,head)
    assert len(git(repo,"ls-tree","-r","--name-only",head).splitlines())==8972+718
    git(repo,"checkout","--detach",tested)
    check("Native CLI accepts full-scale fictional 359-record editorial batch",lambda:check_cli(repo,["--base",accepted,"--head",head,"--merge",tested]))
    check("Native CLI independently validates full 9,690-file editorial main",lambda:check_cli(repo,["--snapshot",tested]))

    git(repo,"switch","main")
    git(repo,"merge","--no-ff","-m","FICTIONAL accepted editorial batch","full-editorial-batch")
    accepted=git(repo,"rev-parse","HEAD")
    git(repo,"update-ref","refs/remotes/origin/main",accepted)
    git(repo,"switch","-c","full-inventory-activation")
    for index,n in enumerate(range(1,8579,50),101):
        add_activation(repo,f"COEX-Q{n:04d}",index)
    head=commit(repo);tested=merge(repo,accepted,head)
    git(repo,"checkout","--detach",tested)
    check("Native CLI validates fictional 172-activation batch across full inventory",lambda:check_cli(repo,["--base",accepted,"--head",head,"--merge",tested]))
    check("Native CLI independently verifies activated full inventory main",lambda:check_cli(repo,["--snapshot",tested]))

print(f"{passed-prior}/{passed-prior} initial registration workflow cases passed.")
