"""Offline production-format registration gate for an independently trusted Git store.

Inspects exact committed blobs, never checks out or executes candidate code, and
never merges or publishes. The caller authenticates the owner approval and main
ref independently. This initial pilot gate accepts approved data only for new
or modified records. An explicitly scoped pilot maintenance helper is tested offline;
publication, takedown and live maintenance remain separately authorised.
"""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
from load_canonical import (load, verify_history, strict_json, require, LoadError,
                            ROOTS, LEDGER, MARKER, read_regular)
from storage_paths import entity_path, relationship_path, publication_paths, methodology_path
from id_allocator import plan_retirement

def git(repo,*args,input_bytes=None):
    env={k:os.environ[k] for k in ('PATH','HOME','LANG','LC_ALL','SYSTEMROOT') if k in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_REPLACE_OBJECTS='1',GIT_TERMINAL_PROMPT='0',
               GIT_NO_LAZY_FETCH='1')
    proc=subprocess.run(['git','--no-replace-objects','-C',str(repo),*args],
                        input=input_bytes,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=False)
    require(proc.returncode==0,'GIT_READ','Git object read failed')
    return proc.stdout

def commit_id(repo,value):
    require(isinstance(value,str) and bool(re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})',value)),
            'COMMIT_ID','Full lowercase commit hash required')
    require(git(repo,'cat-file','-t',value).strip()==b'commit','COMMIT_ID','Object must be a commit')
    return value

def main_id(repo,ref='refs/heads/main'):
    require(ref in ('refs/heads/main','refs/remotes/origin/main'),'MAIN_REF','Unsupported trusted main ref')
    return git(repo,'rev-parse','--verify',ref).decode('ascii').strip()

def entries(repo,commit):
    result={}
    for row in git(repo,'ls-tree','-r','-z','--full-tree',commit).split(b'\x00'):
        if not row:continue
        attr,raw=row.split(b'\t',1)
        mode,typ,oid=attr.decode('ascii').split()
        try:name=raw.decode('utf-8')
        except UnicodeDecodeError as exc:raise LoadError('TREE_PATH','Non UTF-8 Git tree path') from exc
        require(name not in result,'TREE_PATH','Duplicate tree path')
        result[name]=(mode,typ,oid)
    return result

def data_path(name):
    return name.split('/',1)[0] in ROOTS

def check_path(name):
    parts=name.split('/')
    require(all(p not in ('.','..') and bool(re.fullmatch(r'[A-Za-z0-9_.-]+',p)) for p in parts),
            'TREE_PATH','Invalid canonical Git path: '+name)

def read_blobs(repo,tree,names):
    """Read exact blob object IDs in bounded batches; validate every response."""
    names=list(names)
    for start in range(0,len(names),128):
        group=names[start:start+128]
        ids=[]
        for name in group:
            mode,typ,oid=tree[name]
            require(mode=='100644' and typ=='blob','TREE_MODE','Only regular non-executable files permitted')
            require(bool(re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})',oid)), 'TREE_OBJECT','Invalid object ID')
            ids.append(oid)
        raw=git(repo,'cat-file','--batch',input_bytes=('\n'.join(ids)+'\n').encode('ascii'))
        pos=0
        for name,oid in zip(group,ids):
            end=raw.find(b'\n',pos)
            require(end>=0,'TREE_OBJECT','Missing batch header')
            fields=raw[pos:end].split()
            require(len(fields)==3 and fields[0]==oid.encode('ascii') and fields[1]==b'blob'
                    and fields[2].isdigit(),'TREE_OBJECT','Unexpected batch object response')
            size=int(fields[2]);begin=end+1;pos=begin+size
            require(pos<len(raw) and raw[pos:pos+1]==b'\n','TREE_OBJECT','Truncated batch object')
            yield name,raw[begin:pos]
            pos+=1
        require(pos==len(raw),'TREE_OBJECT','Unexpected trailing batch bytes')

def snapshot(repo,tree,dest):
    dest.mkdir()
    names=sorted(n for n in tree if data_path(n))
    for name in names:check_path(name)
    for name,value in read_blobs(repo,tree,names):
        target=dest/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(value)

def check_approval(path,repo,base,candidate,owner):
    # The receipt must be provided from outside the repository by the trusted
    # caller, not discovered in the proposed commit. It is not a signature.
    path=Path(path)
    require(not path.resolve().is_relative_to(repo.resolve()),'APPROVAL_LOCATION','Approval must be external to the repository')
    a=strict_json(read_regular(path),'external approval')
    required={'schema_version','base_commit','candidate_commit','approver','decision','scope'}
    require(isinstance(a,dict) and set(a)==required and a['schema_version']=='1.0',
            'APPROVAL_SHAPE','Expected v1.0 approval receipt')
    require(a['base_commit']==base and a['candidate_commit']==candidate,'APPROVAL_REVISION','Approval must bind exact base and candidate')
    require(bool(owner.strip()) and a['approver']==owner,'APPROVAL_OWNER','Approval owner mismatch')
    require(a['decision']=='approved' and a['scope']=='public-repository-registration',
            'APPROVAL_SCOPE','Explicit registration-only approval required')

def _check_pilot_maintenance(b,c,changes,operation,targets):
    """Narrow pilot policy: approved hierarchy metadata; no live use or redaction."""
    require(operation in ('correction','withdrawal'),'MAINTENANCE_OPERATION','Unknown maintenance operation')
    require(isinstance(targets,(list,tuple)) and bool(targets) and all(isinstance(x,str) for x in targets)
            and len(set(targets))==len(targets),'MAINTENANCE_TARGETS','Explicit unique existing IDs required')
    require(not b.activations, 'ACTIVATION_SEPARATE_GATE',
            'Pilot maintenance is not enabled after research activation')
    before={r['id']:r for r in b.bundle['entities']}; after={r['id']:r for r in c.bundle['entities']}
    paths=set()
    for identifier in targets:
        require(identifier in before and identifier in after,'MAINTENANCE_TARGET','Target must already exist')
        old,new=before[identifier],after[identifier]
        require(old['type'] in ('collection','section','subtopic','research_question'),
                'PILOT_MAINTENANCE_SCOPE','Only pilot hierarchy metadata is covered')
        require(old['publication_state']=='approved' and old['lifecycle'] in ('planned','active'),
                'MAINTENANCE_STATE','Only approved non-retired records are covered')
        if old['type']=='research_question':
            require(old['lifecycle']=='planned' and old['discussion'] is None and old['synthesis_status']=='none'
                    and not any(p['entity_id']==identifier for p in b.bundle['publications']),
                    'PILOT_MAINTENANCE_SCOPE','Only planned questions without publications or Discussions')
        require(not any(p['entity_id']==identifier and p['publication_state']=='published' for p in b.bundle['publications']),
                'PUBLISHED_MAINTENANCE','Published revisions require separate policy')
        fields={k for k in old.keys()|new.keys() if (k in old)!=(k in new) or old.get(k)!=new.get(k)}
        if operation=='correction':
            require(bool(fields) and fields<={'title','summary','parent_id','order'},'CORRECTION_FIELDS',
                    'Correction may change only scoped hierarchy metadata')
        else:
            require(fields=={'lifecycle','publication_state'} and new['lifecycle']=='retired' and new['publication_state']=='withdrawn',
                    'WITHDRAWAL_FIELDS','Withdrawal changes only lifecycle and publication state')
        paths.add(entity_path(old['type'],identifier).as_posix())
    if operation=='correction':
        require(c.ledger==b.ledger and changes==paths,'MAINTENANCE_SCOPE','Correction must change only designated records, not allocations or history')
    else:
        expected=b.ledger
        for identifier in targets:
            expected=plan_retirement(expected,identifier)
        require(c.ledger==expected,'WITHDRAWAL_LEDGER','Only the designated allocation statuses may become retired')
        require(changes==paths|{LEDGER},'MAINTENANCE_SCOPE','Withdrawal must change only designated records and their ledger statuses')
    # Do not strand live children or propositions. Affected live relations must
    # be dealt with under separate reviewed policy; never silently cascade.
    inactive={rid for rid,r in after.items() if r['lifecycle']=='retired' or r['publication_state']=='withdrawn'}
    for r in after.values():
        if r['id'] not in inactive:
            require(r.get('parent_id') not in inactive and r.get('home_question_id') not in inactive,
                    'MAINTENANCE_DEPENDENCY','Non-retired record depends on withdrawn/retired entity')
    for e in c.bundle['relationships']:
        if e['publication_state']!='withdrawn':
            require(e['from'] not in inactive and e['to'] not in inactive,
                    'MAINTENANCE_DEPENDENCY','A non-withdrawn relationship references a retired entity')
    for p in c.bundle['publications']:
        if p['publication_state']!='withdrawn' and p['entity_id'] not in inactive:
            require(not inactive.intersection(p.get('related_record_ids',[])),
                    'MAINTENANCE_DEPENDENCY','A retained approved/publication record references a retired entity')


def _validate_change(repo,base,candidate,*,main_ref='refs/heads/main',approval_check=None,maintenance=None):
    """Shared committed-object and history validation; never approves or merges."""
    repo=Path(repo).resolve()
    base=commit_id(repo,base);candidate=commit_id(repo,candidate)
    require(base==main_id(repo,main_ref),'STALE_MAIN','Base differs from trusted local main')
    raw=git(repo,'cat-file','commit',candidate)
    parents=[line[7:].decode('ascii') for line in raw.split(b'\n\n',1)[0].split(b'\n') if line.startswith(b'parent ')]
    require(parents==[base],'CANDIDATE_PARENT','Candidate must be a single direct child of trusted main')
    if approval_check is not None:
        approval_check(repo,base,candidate)
    before,after=entries(repo,base),entries(repo,candidate)
    require(MARKER not in before and MARKER not in after,'FIXTURE_RELEASE','Fixture marker in Git tree')
    changes={name for name in before.keys()|after.keys() if before.get(name)!=after.get(name)}
    require(bool(changes),'EMPTY_CHANGE','No candidate data change')
    require(not any(n.startswith('registry/activations/') for n in changes),
            'ACTIVATION_SEPARATE_GATE','Activation requires its independent registration gate')
    for name in sorted(changes):
        require(data_path(name),'PROTECTED_PATH','Non-data tree changed: '+name)
        require(PurePosixPath(name).name!='README.md','PROTECTED_PATH','README changes require separate integration review')
        require(name in after,'DELETION_BLOCKED','Pilot gate does not delete committed files: '+name)
    with tempfile.TemporaryDirectory(prefix='coex-git-validation-') as tmp:
        root=Path(tmp)
        snapshot(repo,before,root/'base')
        snapshot(repo,after,root/'candidate')
        b=load(root/'base',production=True,allow_empty_base=True)
        c=load(root/'candidate',production=True)
        verify_history(b,c,b.digest)
        if maintenance is not None:
            _check_pilot_maintenance(b,c,changes,*maintenance)
        else:
            # Registration scope: permit only approved new/modified records.
            # Published metadata, withdrawn records, and past revisions need a
            # separate permission and policy path. This does not publish anything.
            for group,path_for in [
                ('entities',lambda r:entity_path(r['type'],r['id'])),
                ('relationships',lambda r:relationship_path(r['id'])),
                ('publications',lambda r:publication_paths(r['entity_id'],r['kind'],r['version'])[0]),
                ('methodologies',lambda r:methodology_path(r['version']))]:
                for record in c.bundle[group]:
                    name=path_for(record).as_posix()
                    if name in changes:
                        require(record['publication_state']=='approved','REGISTRATION_ONLY',
                                'Changed records must be approved, not draft/published/withdrawn: '+name)
                        if record.get('type')=='research_question':
                            require(record['lifecycle']=='planned' and record['discussion'] is None,
                                    'PLANNED_ONLY','Initial registration accepts planned questions only')
        # An existing accepted publication or methodology is frozen even if
        # only the body/guidance changed. Other Markdown changes must have
        # matching newly-approved metadata; never add unreviewed guidance-only.
        for name in changes:
            if name.endswith('.md'):
                if name.startswith('methodology/guidance/'):
                    version=PurePosixPath(name).name.removeprefix('research-methodology-v').removesuffix('.md')
                    meta=methodology_path(version).as_posix()
                else:meta=str(PurePosixPath(name).with_suffix('.json'))
                require(meta in changes,'BODY_WITHOUT_METADATA','Changed prose requires corresponding changed metadata')
        require(base==main_id(repo,main_ref),'STALE_MAIN','Trusted main changed while checking; repeat')
        return {'base_commit':base,'candidate_commit':candidate,'base_snapshot_sha256':b.digest,
                'candidate_snapshot_sha256':c.digest,'changed_files':len(changes),
                'records':{k:len(v) for k,v in c.bundle.items() if isinstance(v,list)}}

def validate_structure(repo,base,candidate,*,main_ref='refs/heads/main',approval_check=None):
    """Registration-format technical checks only; separate owner decision required."""
    return _validate_change(repo,base,candidate,main_ref=main_ref,approval_check=approval_check)


def validate_maintenance(repo,base,candidate,*,operation,targets,main_ref='refs/heads/main'):
    """Technical pilot maintenance rehearsal only; not called by live Actions data path.

    The caller supplies the exact owner-reviewed operation and target IDs. This
    function validates the committed candidate and never interprets a PR comment,
    authenticates its owner, writes a ref, changes rights or authorises release.
    """
    result=_validate_change(repo,base,candidate,main_ref=main_ref,maintenance=(operation,targets))
    return {**result,'operation':operation,'targets':list(targets)}


def validate_candidate(repo,base,candidate,approval,owner):
    # Preserve the original private receipt API; CI does not fabricate a receipt.
    return validate_structure(repo,base,candidate,approval_check=lambda r,b,h: check_approval(approval,r,b,h,owner))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',required=True,type=Path)
    p.add_argument('--base',required=True)
    p.add_argument('--candidate',required=True)
    p.add_argument('--approval',required=True,type=Path)
    p.add_argument('--expected-owner',required=True)
    a=p.parse_args()
    try:
        result=validate_candidate(a.repo,a.base,a.candidate,a.approval,a.expected_owner)
    except (LoadError,OSError,ValueError) as exc:
        # No raw record bodies or credentials in diagnostic output.
        print('FAIL —',getattr(exc,'code','VALIDATION_ERROR'))
        return 1
    print('PASS — local registration validation; no merge or publication')
    print(json.dumps(result,indent=2))
    return 0
if __name__=='__main__':raise SystemExit(main())
