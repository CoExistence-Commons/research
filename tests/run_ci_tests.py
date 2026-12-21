"""Test the native Actions repository preparation checks in fictional local Git histories."""
from pathlib import Path
import shutil
import sys
import tempfile
from run_production_tests import git,commit,proposed,Q,patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from check_repository import CORE,PREPARATION_FILES,check_pr,check_binding,check_snapshot,tree_id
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
run("Valid fictional production-formatted candidate still blocked",expanded=True,data=True,code="REGISTRATION_DISABLED")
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
