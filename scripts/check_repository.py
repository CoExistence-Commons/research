"""Ordinary GitHub Actions checks for the complete initial inventory registration workflow.

Reads committed objects, never approves, merges, publishes or registers research.
The workflow and operator must establish the trust of the base and its tools.
"""
import argparse
import hashlib
from collections import Counter
from pathlib import Path
import re
import tempfile
from validate_production import (git,commit_id,entries,data_path,validate_structure,main_id,snapshot,read_blobs)
from load_canonical import require,LoadError,load,LEDGER
from storage_paths import entity_path,methodology_path,publication_paths,PREFIXES,is_activation_path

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
# Only the first approved metadata-only pilot can be introduced from the
# empty preparation tree. These are format/scope checks, not editorial approval
# or verification of any particular historical source record.
PILOT_COUNTS = {"collection": 1, "section": 17, "subtopic": 325, "research_question": 8578}
PILOT_GUIDANCE = "methodology/guidance/research-methodology-v0.11.md"
PILOT_METHOD = methodology_path("0.11").as_posix()
PILOT_ADDITIONS = {
    entity_path(kind,f"COEX-{PREFIXES[kind]}{n:04d}").as_posix()
    for kind,count in PILOT_COUNTS.items() for n in range(1,count+1)
} | {LEDGER,PILOT_METHOD,PILOT_GUIDANCE}
PILOT_FILES = PREPARATION_FILES | PILOT_ADDITIONS
# Native Discussion form paths are technical files, not canonical data.
# Only these community categories are authorised for this implementation.
DISCUSSION_FORMS = {
    ".github/DISCUSSION_TEMPLATE/research-proposals.yml",
    ".github/DISCUSSION_TEMPLATE/research-corpus.yml",
    ".github/DISCUSSION_TEMPLATE/lexikon.yml",
    ".github/DISCUSSION_TEMPLATE/project-methodology-feedback.yml",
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

def editorial_path(name):
    """Only exact versioned context (S/T) and scenario (Q) JSON/Markdown pairs."""
    m=re.fullmatch(r"research/COEX-([STQ])/[0-9]+-[0-9]+/(COEX-[STQ][0-9]{4,})/(context|scenario)-v([0-9]{3,})\.(json|md)",name)
    if not m:return False
    prefix,identifier,kind,digits,ext=m.groups()
    try:
        version=int(digits)
        return name==publication_paths(identifier,kind,version)[0 if ext=="json" else 1].as_posix()
    except ValueError:return False

def editorial_extras(tree):
    extras=set(tree)-PILOT_FILES-DISCUSSION_FORMS
    require(PILOT_FILES<=set(tree) and all(editorial_path(n) or is_activation_path(n) for n in extras),
            "PILOT_FROZEN","Only versioned editorial pairs, first activation records or the scoped Discussion forms may extend the full inventory")
    return extras

def plain_text(text,limit):
    # Deliberately constrained editorial paragraphs, not arbitrary executable HTML,
    # embedded resources, external links, Markdown headings or code.
    return (bool(text.strip()) and len(text)<=limit and
            not re.search(r"[<>\x60]|\]\s*\(|https?://|(?m:^\s*#)|[\x00-\x08\x0b-\x0c\x0e-\x1f]",text,re.I))

def check_editorial_content(data,root):
    for p in data.bundle["publications"]:
        kind=p["kind"];ident=p["entity_id"]
        require(kind in ("context","scenario") and p["publication_state"]=="approved",
                "EDITORIAL_STATE","Only owner-reviewed context/scenario records are admitted")
        require(p["rights"]["scope"]=="original_record" and p["rights"]["clearance"]=="cleared",
                "EDITORIAL_RIGHTS","Independent original content clearance required")
        require(all(q["kind"] in (("wordpress","editorial") if kind=="context" else ("editorial",))
                    and q.get("sha256") for q in p["provenance"]),
                "EDITORIAL_PROVENANCE","Explicit source evidence required for each provenance entry")
        required={"schema_version","entity_id","kind","version","previous_version","publication_state",
                    "body_path","created_at","approved_at","approved_by","attribution","rights","provenance",
                    "change_note","body_sha256","source_entity_sha256"}
        if kind=="scenario":required.add("fictional")
        require(set(p)==required,"EDITORIAL_FIELDS","No synthesis assessments, publication timestamp or other fields")
        entity_kind={"S":"section","T":"subtopic","Q":"research_question"}[ident.split("-")[1][0]]
        path=entity_path(entity_kind,ident).as_posix()
        require(data.files.get(path)==p["source_entity_sha256"],"EDITORIAL_ENTITY_HASH","Context revision must bind exact registered entity")
        raw=(root/p["body_path"]).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==p["body_sha256"],"EDITORIAL_BODY_HASH","Content body digest mismatch")
        require(len(raw)<=64000,"EDITORIAL_BODY","Content exceeds bounded size")
        text=raw.decode("utf-8")
        if kind=="context":
            prefix="## Governing philosophical question\n\n";separator="\n\n## Description\n\n"
            require(text.startswith(prefix) and text.endswith("\n") and text.count(separator)==1,
                    "EDITORIAL_BODY","Context requires the two documented headings")
            question,description=text[len(prefix):].split(separator)
            require(plain_text(question,3000) and question.strip().endswith("?") and plain_text(description,12000),
                    "EDITORIAL_BODY","Expected governing question and plain-text description")
        else:
            require(p["fictional"] is True and plain_text(text,12000),
                    "EDITORIAL_BODY","Scenario must be explicitly fictional plain text")

def check_snapshot(repo,sha,*,bootstrap=False,pilot=False,supplements=None):
    commit_id(repo,sha)
    tree=entries(repo,sha)
    expected=CORE if bootstrap else ((PILOT_FILES | (supplements or set())) if pilot else PREPARATION_FILES)
    require(set(tree)==expected,"TRACKED_SCOPE","Unexpected or missing tracked paths")
    for name,value in read_blobs(repo,tree,sorted(expected)):
        require(bool(value),"EMPTY_FILE","Unexpected empty file")
        if data_path(name) and name in PREPARATION_FILES:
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

def check_pilot_snapshot(repo,sha):
    """Validate the complete committed initial inventory, not its working tree."""
    tree=entries(repo,sha)
    extras=editorial_extras(tree)
    forms=set(tree)&DISCUSSION_FORMS
    tree=check_snapshot(repo,sha,pilot=True,supplements=extras|forms)
    for name in forms:
        value=blob(repo,tree,name)
        require(len(value)<=32768,"DISCUSSION_FORM_SIZE","Discussion form exceeds 32 KiB")
        try: text=value.decode("utf-8")
        except UnicodeDecodeError as exc: raise LoadError("DISCUSSION_FORM_ENCODING","Discussion form must be UTF-8") from exc
        require(bool(text.strip()),"EMPTY_FILE","Discussion form must not be blank")
    with tempfile.TemporaryDirectory(prefix="coex-first-pilot-") as tmp:
        root=Path(tmp)/"snapshot"
        snapshot(repo,tree,root)
        data=load(root,production=True)
        records=data.bundle["entities"]
        require(Counter(r["type"] for r in records)==PILOT_COUNTS,
                "PILOT_SCOPE","Expected exact initial collection, section, topic and question inventory")
        require(not data.bundle["relationships"],"PILOT_SCOPE","No relationships in editorial-only scope")
        check_editorial_content(data,root)
        require(all(r["publication_state"]=="approved" and r["lifecycle"]!="retired"
                    and "content_path" not in r for r in records),
                "PILOT_STATE","Approved metadata only; no retired or content-bearing records")
        sections={r["id"] for r in records if r["type"]=="section"}
        topics=[r for r in records if r["type"]=="subtopic"]
        questions=[r for r in records if r["type"]=="research_question"]
        require({r["parent_id"] for r in topics}==sections,
                "PILOT_HIERARCHY","Every registered section must contain a topic")
        require({r["parent_id"] for r in questions}=={r["id"] for r in topics},
                "PILOT_HIERARCHY","Every registered topic must contain a question")
        require(all(r["lifecycle"]=="planned" and r["discussion"] is None
                    and r["synthesis_status"]=="none"
                    and isinstance(r.get("summary"),str) and bool(r["summary"].strip())
                    for r in questions),"PILOT_QUESTION","Planned governing questions only")
        # Preserve distinct historic identifiers without pretending to verify
        # their exact source values. Questions were embedded in topic posts,
        # not independent WordPress posts.
        def ref_value(record,system,kind):
            values=[ref["value"] for ref in record.get("legacy_refs",[])
                    if ref["system"]==system and ref["kind"]==kind]
            require(len(values)==1,"PILOT_LEGACY","Expected one distinct legacy reference")
            return values[0]
        section_numbers={r["id"]:ref_value(r,"historic_number","display_number")
                         for r in records if r["type"]=="section"}
        require(set(section_numbers.values())=={str(n) for n in range(1,PILOT_COUNTS["section"]+1)},
                "PILOT_LEGACY","Expected all distinct historical section numbers")
        topic_numbers={r["id"]:ref_value(r,"historic_number","display_number") for r in topics}
        require(len(set(topic_numbers.values()))==len(topics)
                and all(re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*", topic_numbers[t["id"]])
                        and topic_numbers[t["id"]].rsplit(".",1)[0]==section_numbers[t["parent_id"]]
                        for t in topics),"PILOT_LEGACY","Distinct topic numbers must match historical section")
        labels=[ref_value(q,"historic_number","display_number") for q in questions]
        require(len(set(labels))==len(questions)
                and all(re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*\.(?:[1-9][0-9]*|P[0-9]+)", label)
                        and label.rsplit(".",1)[0]==topic_numbers[q["parent_id"]]
                        for q,label in zip(questions,labels)),
                "PILOT_LEGACY","Distinct historical question numbers must match historical topic")
        require(not any(ref["system"]=="wordpress" and ref["kind"] in ("post_id","url")
                        for q in questions for ref in q.get("legacy_refs",[])),
                "PILOT_LEGACY","Questions have no verified individual WordPress post or URL")
        parents_for_pilot=[r for r in records if r["type"] in ("section","subtopic")]
        for kind in ("post_id","url"):
            values=[ref_value(r,"wordpress",kind) for r in parents_for_pilot]
            require(len(set(values))==len(parents_for_pilot),
                    "PILOT_LEGACY","Duplicate legacy WordPress parent reference")
        require(all(a["status"]=="registered" for a in data.ledger["allocations"].values()),
                "PILOT_STATE","Initial allocations must be registered")
        methods=data.bundle["methodologies"]
        require(len(methods)==1 and methods[0]["version"]=="0.11"
                and methods[0]["publication_state"]=="approved",
                "PILOT_METHOD","Only approved methodology v0.11")
        method=methods[0]
        require({r["id"] for r in method["lenses"]}=={f"L{i:02d}" for i in range(1,8)}
                and {r["id"] for r in method["factors"]}=={f"F{i}" for i in range(1,41)}
                and {r["id"] for r in method["principles"]}=={"AP-RCP","AP-DIF","AP-REV"},
                "PILOT_METHOD","Only the 7/40/3 inventory")
    return tree

def check_registration_delta(repo,base,head):
    # The first pilot must start from the exact empty preparation shape;
    # preserve every prior path and add exactly the scoped 29 paths.
    before=check_snapshot(repo,base)
    after=entries(repo,head)
    require(set(after)==PILOT_FILES,"PILOT_SCOPE","Initial inventory must add exactly 8,924 allowed paths")
    require(all(after.get(n)==v for n,v in before.items()),
            "PILOT_MIXED_CHANGE","No changes to existing files in registration")
    return check_pilot_snapshot(repo,head)

def check_technical_delta(before,after,*,installing=False,populated=False):
    require(all(before.get(n)==after.get(n) for n in CORE-{WORKFLOW}),
            "BOOTSTRAP_CHANGED","Existing bootstrap files must be preserved")
    for n in PREPARATION_FILES:
        if data_path(n) and not installing:
            require(before.get(n)==after.get(n),"CANONICAL_PLACEHOLDER","Canonical notices stay unchanged")
    if populated:
        require(all(before.get(n)==after.get(n) for n in PILOT_ADDITIONS),
                "PILOT_FROZEN","No subsequent data changes authorised")

def check_registered_delta(repo,base,head):
    """Freeze original registry and historical overlays; append one reviewed data kind at a time."""
    before=check_pilot_snapshot(repo,base)
    after=entries(repo,head)
    old=editorial_extras(before)
    new=editorial_extras(after)
    require(old<=new,"PILOT_FROZEN","Accepted editorial history cannot be deleted")
    require(all(before[n]==after.get(n) for n in PILOT_ADDITIONS|old),
            "PILOT_FROZEN","Original inventory and accepted editorial revisions remain unchanged")
    additions=new-old
    form_delta={n for n in DISCUSSION_FORMS if before.get(n)!=after.get(n)}
    activation_additions={n for n in additions if is_activation_path(n)}
    if activation_additions:
        require(not form_delta and additions==activation_additions and all(after.get(n)==v for n,v in before.items()),
                "ACTIVATION_MIXED_CHANGE","Activation batch must add only activation records")
    elif additions:
        require(not form_delta and all(after.get(n)==v for n,v in before.items()),
                "EDITORIAL_MIXED_CHANGE","An editorial addition must not modify existing files")
        require(all((n.rsplit(".",1)[0]+(".md" if n.endswith(".json") else ".json")) in additions for n in additions),
                "EDITORIAL_PAIR","New revision requires its paired metadata and body")
    else:
        check_technical_delta(before,after,populated=True)
        if form_delta:
            require(all(before.get(n)==after.get(n)
                        for n in (before.keys()|after.keys())-DISCUSSION_FORMS),
                    "DISCUSSION_FORM_MIXED_CHANGE","Discussion form updates must be a separate technical PR")
    return check_pilot_snapshot(repo,head)

def check_pr(repo,base,head,merge):
    require(main_id(repo,REMOTE_MAIN)==base,"STALE_MAIN","Fetched main differs from event base")
    tree=check_binding(repo,base,head,merge)
    before=entries(repo,base);after=entries(repo,head)
    installing=set(before)==CORE
    populated=PILOT_FILES<=set(before)
    if populated:
        check_registered_delta(repo,base,head)
    else:
        check_snapshot(repo,base,bootstrap=installing)
        changes={n for n in before.keys()|after.keys() if before.get(n)!=after.get(n)}
        nonplaceholder_data={n for n in changes if data_path(n) and n not in PREPARATION_FILES}
        if nonplaceholder_data:
            require(not installing,"TECHNICAL_ONLY","Initial installation cannot include research data")
            # Use existing trusted-base production validation, then narrow the
            # scope. No private approval receipt is fabricated by Actions.
            validate_structure(repo,base,head,main_ref=REMOTE_MAIN)
            check_registration_delta(repo,base,head)
        else:
            check_snapshot(repo,head)
            check_technical_delta(before,after,installing=installing)
    require(main_id(repo,REMOTE_MAIN)==base,"STALE_MAIN","Fetched main changed during check")
    return tree

def check_main_snapshot(repo,sha):
    # Preserve preparation-only main verification. A populated main must
    # independently validate the actual merge ancestry and permitted delta.
    after=entries(repo,sha)
    if set(after)==PREPARATION_FILES:
        require(not any(PILOT_ADDITIONS.intersection(entries(repo,p))
                        for p in parents(repo,sha)),
                "PILOT_FROZEN","Accepted pilot cannot be removed from main")
        return check_snapshot(repo,sha)
    require(PILOT_FILES<=set(after),"PILOT_FROZEN","Original accepted inventory must remain present")
    ps=parents(repo,sha)
    require(len(ps)==2,"MERGE_PARENTS","Populated main requires a normal merge commit")
    base,head=ps
    check_binding(repo,base,head,sha)
    before=entries(repo,base)
    if set(before)==PREPARATION_FILES:
        return check_registration_delta(repo,base,head)
    return check_registered_delta(repo,base,head)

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
            check_main_snapshot(a.repo,a.snapshot)
        elif all([a.base,a.head,a.merge]) and not a.snapshot:
            require(git(a.repo,"rev-parse","HEAD").decode("ascii").strip()==a.merge,"WRONG_CHECKOUT","Expected exact test merge checkout")
            check_pr(a.repo,a.base,a.head,a.merge)
        else:
            raise LoadError("INPUT","Provide snapshot or base/head/merge")
    except (LoadError,ValueError,OSError,KeyError) as exc:
        # Do not expose record content, paths or private approval evidence.
        print("FAIL —",getattr(exc,"code","VALIDATION_ERROR"))
        return 1
    print("PASS — repository checks; no owner approval or publication")
    return 0
if __name__=="__main__":raise SystemExit(main())
