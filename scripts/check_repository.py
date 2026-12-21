"""Ordinary GitHub Actions repository checks; preparation only.

Reads committed objects, never approves, merges, publishes or registers research.
The workflow and operator must establish the trust of the base and its tools.
"""
import argparse
from pathlib import Path
from validate_production import (git,commit_id,entries,data_path,validate_structure,main_id)
from load_canonical import require,LoadError

CORE = {
    ".gitignore", "README.md", "LICENSE.md", "LICENSES/MIT.txt",
    "LICENSES/CC-BY-NC-SA-4.0.md", ".github/workflows/coex-bootstrap.yml",
}
PREPARATION_FILES = {
    '.github/workflows/coex-bootstrap.yml',
    '.gitignore',
    'LICENSE.md',
    'LICENSES/CC-BY-NC-SA-4.0.md',
    'LICENSES/MIT.txt',
    'README.md',
    'VALIDATION.md',
    'config/schema-origin.json',
    'config/storage-layout.json',
    'corpus/references/README.md',
    'lexikon/terms/README.md',
    'methodology/README.md',
    'registry/arguments/README.md',
    'registry/claims/README.md',
    'registry/collections/README.md',
    'registry/questions/README.md',
    'registry/relationships/README.md',
    'registry/sections/README.md',
    'registry/subtopics/README.md',
    'requirements-dev.txt',
    'research/README.md',
    'schemas/methodology.schema.json',
    'schemas/publication.schema.json',
    'schemas/relationship.schema.json',
    'schemas/research-entity.schema.json',
    'scripts/check_repository.py',
    'scripts/id_allocator.py',
    'scripts/load_canonical.py',
    'scripts/review_simulation.py',
    'scripts/storage_paths.py',
    'scripts/validate_bundle.py',
    'scripts/validate_production.py',
    'tests/fixtures/content/q1-opening.md',
    'tests/fixtures/content/q2-opening.md',
    'tests/fixtures/content/q2-synthesis-v001.md',
    'tests/fixtures/content/q2-synthesis-v002.md',
    'tests/fixtures/content/topic-a.md',
    'tests/fixtures/content/topic-b.md',
    'tests/fixtures/invalid-examples.json',
    'tests/fixtures/valid-bundle.json',
    'tests/run_acceptance_tests.py',
    'tests/run_ci_tests.py',
    'tests/run_identity_tests.py',
    'tests/run_loader_tests.py',
    'tests/run_production_tests.py',
    'tests/run_review_tests.py',
    'tests/run_schema_tests.py',
    'tests/run_storage_tests.py',
}
WORKFLOW = ".github/workflows/coex-bootstrap.yml"
REMOTE_MAIN = "refs/remotes/origin/main"
PLACEHOLDER = b"# Reserved directory\n\nLocal scaffold only. No real CoEx record, identifier or source material has been registered. Approved records will be added here only after the applicable authorization and validation gates.\n"

METHODOLOGY_PLACEHOLDER = b'# Methodology \xe2\x80\x94 intentional placeholders only\n\nReserve versioned records for the seven established comparative lenses L01\xe2\x80\x93L07, actual F1\xe2\x80\x93F40 cross-cutting factors, and AP-RCP, AP-DIF, AP-REV. Import the owner-approved actual definitions and version/provenance only after permission. No actual methodology or factor descriptions are included in this scaffold. Test-only fake factor labels are isolated under tests/fixtures and must never be deployed or copied to canonical records.\n'

def parents(repo,sha):
    raw=git(repo,"cat-file","commit",sha)
    return [line[7:].decode("ascii") for line in raw.split(b"\n\n",1)[0].split(b"\n") if line.startswith(b"parent ")]

def tree_id(repo,sha):
    return git(repo,"rev-parse",sha+"^{tree}").decode("ascii").strip()

def check_binding(repo,base,head,merge):
    for value in (base,head,merge):commit_id(repo,value)
    require(parents(repo,head)==[base],"CANDIDATE_PARENT","Expected one direct-child proposal")
    require(parents(repo,merge)==[base,head],"MERGE_PARENTS","Expected ordered base, head")
    require(tree_id(repo,merge)==tree_id(repo,head),"MERGE_TREE","Merge tree differs from reviewed proposal")
    return tree_id(repo,head)

def blob(repo,tree,name):
    mode,typ,oid=tree[name]
    require(mode=="100644" and typ=="blob","TREE_MODE","Only regular non-executable files permitted")
    value=git(repo,"cat-file","blob",oid)
    require(bool(value),"EMPTY_FILE","Unexpected empty file")
    return value

def check_snapshot(repo,sha,*,bootstrap=False):
    commit_id(repo,sha)
    tree=entries(repo,sha)
    expected=CORE if bootstrap else PREPARATION_FILES
    require(set(tree)==expected,"TRACKED_SCOPE","Unexpected or missing tracked paths; no data registration enabled")
    for name in sorted(expected):
        value=blob(repo,tree,name)
        if data_path(name):
            require(value==(METHODOLOGY_PLACEHOLDER if name=="methodology/README.md" else PLACEHOLDER),"CANONICAL_PLACEHOLDER","Only the reserved-directory notice is allowed")
    for name,links in {
        "README.md":["(LICENSE.md)"],
        "LICENSE.md":["(LICENSES/MIT.txt)","(LICENSES/CC-BY-NC-SA-4.0.md)"],
    }.items():
        body=blob(repo,tree,name).decode("utf-8")
        require(all(link in body for link in links),"LICENCE_LINK","Required licence link missing")
    ignored=set(blob(repo,tree,".gitignore").decode("utf-8").splitlines())
    required={".env",".env.*","*.key","*.pem","private/","secrets/","archives/","raw-discussion-exports/","drafts-private/"}
    require(required<=ignored,"IGNORE_PATTERNS","Required private-file ignore pattern missing")
    return tree

def check_pr(repo,base,head,merge):
    require(main_id(repo,REMOTE_MAIN)==base,"STALE_MAIN","Fetched main differs from event base")
    tree=check_binding(repo,base,head,merge)
    before=entries(repo,base);after=entries(repo,head)
    # First installation is a separately owner-reviewed technical change.
    installing=set(before)==CORE
    check_snapshot(repo,base,bootstrap=installing)
    # A subsequent data-only proposal can be technically checked from trusted
    # base code, but must fail until a separately approved later stage enables it.
    changes={n for n in before.keys()|after.keys() if before.get(n)!=after.get(n)}
    nonplaceholder_data={n for n in changes if data_path(n) and n not in PREPARATION_FILES}
    if nonplaceholder_data:
        require(not installing,"TECHNICAL_ONLY","Initial installation cannot include research data")
        validate_structure(repo,base,head,main_ref=REMOTE_MAIN)
        raise LoadError("REGISTRATION_DISABLED","Preparation phase; real registration not authorised")
    check_snapshot(repo,head)
    require(all(before.get(n)==after.get(n) for n in CORE-{WORKFLOW}),
            "BOOTSTRAP_CHANGED","Existing bootstrap files must be preserved in this integration")
    # Canonical placeholder files must not turn into arbitrary research text.
    for n in PREPARATION_FILES:
        if data_path(n):
            if not installing:
                require(before.get(n)==after.get(n),"CANONICAL_PLACEHOLDER","Canonical placeholders stay unchanged")
            else:
                require(blob(repo,after,n)==(METHODOLOGY_PLACEHOLDER if n=="methodology/README.md" else PLACEHOLDER),
                        "CANONICAL_PLACEHOLDER","Initial canonical placeholders must be empty notices")
    require(main_id(repo,REMOTE_MAIN)==base,"STALE_MAIN","Fetched main changed during check")
    return tree

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--snapshot")
    p.add_argument("--base")
    p.add_argument("--head")
    p.add_argument("--merge")
    a=p.parse_args()
    try:
        if a.snapshot and not any([a.base,a.head,a.merge]):
            require(git(a.repo,"rev-parse","HEAD").decode("ascii").strip()==a.snapshot,"WRONG_CHECKOUT","Snapshot must be current checkout")
            check_snapshot(a.repo,a.snapshot)
        elif all([a.base,a.head,a.merge]) and not a.snapshot:
            require(git(a.repo,"rev-parse","HEAD").decode("ascii").strip()==a.merge,"WRONG_CHECKOUT","Expected exact test merge checkout")
            check_pr(a.repo,a.base,a.head,a.merge)
        else:
            raise LoadError("INPUT","Provide snapshot or base/head/merge")
    except (LoadError,ValueError,OSError,KeyError) as exc:
        # Do not expose record content, paths or private approval evidence.
        print("FAIL —",getattr(exc,"code","VALIDATION_ERROR"))
        return 1
    print("PASS — repository preparation checks; no approval, registration or publication")
    return 0
if __name__=="__main__":raise SystemExit(main())
