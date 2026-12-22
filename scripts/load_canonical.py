"""Read-only canonical repository loader and history checks.

The root is an offline controlled snapshot. The CLI remains synthetic-only;
production-format checks are used by the independently trusted Git validator. This does not import data, write a
ledger, publish, or authenticate a Git revision. The trusted base must be
obtained independently by the caller. Never use mutable/untrusted live trees.
"""
from dataclasses import dataclass, field
from datetime import datetime
import argparse
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
from storage_paths import LAYOUT, DIRS, entity_path, relationship_path, publication_paths, methodology_path, activation_path, is_activation_path
from id_allocator import match_registry, verify_transition, ledger_digest, IdentityError, empty_ledger
from validate_bundle import validate

MARKER = 'fixture-only.json'
LEDGER = LAYOUT['reserved_allocator_path']
ROOTS = ('registry', 'corpus', 'lexikon', 'research', 'methodology')
BASE_DIRS = set(DIRS.values()) | {LAYOUT['relationship_directory'], 'research', 'methodology',
                                 'registry','corpus','lexikon'}
GUIDANCE = LAYOUT['methodology_guidance_directory']

class LoadError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(f'{code}: {detail}')

def require(ok, code, detail):
    if not ok:
        raise LoadError(code, detail)

def strict_json(raw, name):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'DUPLICATE_JSON_KEY', name + ': ' + key)
            result[key] = value
        return result
    def bad_constant(value):
        raise LoadError('NONFINITE_JSON', name + ': ' + value)
    def finite_float(value):
        parsed=float(value)
        require(math.isfinite(parsed), 'NONFINITE_JSON', name + ': ' + value)
        return parsed
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=bad_constant, parse_float=finite_float)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise LoadError('INVALID_JSON', name + ': ' + str(exc)) from exc

def safe_root(path):
    # Do not resolve before checking components: that would conceal a symlink.
    root = Path(os.path.abspath(path))
    for part in (*reversed(root.parents), root):
        require(not part.is_symlink(), 'SYMLINK', str(part))
    require(root.is_dir(), 'ROOT', str(root))
    return root

def read_regular(path):
    # The fixture is a static local snapshot; O_NOFOLLOW adds protection on
    # the final component. This is not a concurrent adversarial FS sandbox.
    require(not path.is_symlink(), 'SYMLINK', str(path))
    require(path.exists() and stat.S_ISREG(path.stat().st_mode), 'NOT_REGULAR_FILE', str(path))
    require(path.stat().st_nlink == 1, 'HARDLINK', str(path))
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
        with os.fdopen(fd, 'rb') as stream:
            require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'NOT_REGULAR_FILE', str(path))
            return stream.read()
    except OSError as exc:
        raise LoadError('READ_ERROR', str(path)) from exc

def scan(root):
    files = {}
    for base in ROOTS:
        start = root/base
        if not start.exists() and not start.is_symlink():
            continue
        require(not start.is_symlink(), 'SYMLINK', base)
        require(start.is_dir(), 'EXPECTED_DIRECTORY', base)
        def fail(error):
            raise LoadError('READ_ERROR', str(error))
        for folder, dirs, names in os.walk(start, topdown=True, followlinks=False, onerror=fail):
            for name in sorted(dirs):
                p = Path(folder)/name
                require(not p.is_symlink(), 'SYMLINK', str(p))
            dirs.sort()
            for name in sorted(names):
                p = Path(folder)/name
                rel = p.relative_to(root).as_posix()
                files[rel] = read_regular(p)
    return files

def canonical_record(name, record):
    require(isinstance(record, dict), 'RECORD_SHAPE', name)
    try:
        if name.startswith('research/'):
            return 'publications', publication_paths(record['entity_id'],record['kind'],record['version'])[0].as_posix()
        if name.startswith('methodology/versions/'):
            return 'methodologies', methodology_path(record['version']).as_posix()
        if record.get('type') == 'relationship':
            return 'relationships', relationship_path(record['id']).as_posix()
        return 'entities', entity_path(record['type'],record['id']).as_posix()
    except (KeyError, TypeError, ValueError) as exc:
        raise LoadError('RECORD_PATH', name + ': ' + str(exc)) from exc

@dataclass
class Snapshot:
    bundle: dict
    ledger: dict
    files: dict
    digest: str
    activations: dict = field(default_factory=dict)

RESEARCH_REPOSITORY = "CoExistence-Commons/research"


def check_activations(activations, entities, hashes):
    """Validate immutable overlays without rewriting any source entity.

    Discussion identity and content digests are owner attestations, NOT live
    GitHub API verification, signatures or proof of editorial approval.
    """
    by_id = {r['id']: r for r in entities}
    numbers, nodes = set(), set()
    for name, record in activations.items():
        require(isinstance(record, dict) and set(record) == {
            'schema_version', 'entity_id', 'version', 'event',
            'source_entity_sha256', 'discussion', 'opening_sha256',
            'discussion_verified_at', 'approved_at', 'approved_by'
        }, 'ACTIVATION_FIELDS', name)
        ident = record['entity_id']
        require(isinstance(ident, str) and is_activation_path(name)
                and name.split('/')[-2] == ident,
                'ACTIVATION_PATH', name)
        require(record['schema_version'] == '1.0' and type(record['version']) is int
                and record['version'] == 1 and record['event'] == 'activate',
                'ACTIVATION_EVENT', name)
        q = by_id.get(ident)
        require(q is not None and q['type'] == 'research_question'
                and q['lifecycle'] == 'planned' and q['discussion'] is None
                and q['publication_state'] == 'approved' and q['synthesis_status'] == 'none',
                'ACTIVATION_TARGET', name)
        require(record['source_entity_sha256'] == hashes[entity_path('research_question', ident).as_posix()],
                'ACTIVATION_ENTITY_HASH', name)
        require(isinstance(record['opening_sha256'], str)
                and re.fullmatch(r'[0-9a-f]{64}', record['opening_sha256']),
                'ACTIVATION_OPENING_HASH', name)
        approver = record['approved_by']
        require(isinstance(approver, str) and 0 < len(approver) <= 160
                and approver == approver.strip() and approver.isprintable()
                and not any(ch in approver for ch in '<>@'),
                'ACTIVATION_APPROVER', name)
        dates = []
        for key in ('discussion_verified_at', 'approved_at'):
            value = record[key]
            require(isinstance(value, str) and re.fullmatch(
                r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', value),
                'ACTIVATION_DATE', name)
            try:
                dates.append(datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ'))
            except ValueError as exc:
                raise LoadError('ACTIVATION_DATE', name) from exc
        require(dates[0] <= dates[1], 'ACTIVATION_DATE', name)
        d = record['discussion']
        require(isinstance(d, dict) and set(d) == {
            'repository', 'number', 'node_id', 'url', 'title', 'category'
        }, 'ACTIVATION_DISCUSSION', name)
        require(d['repository'] == RESEARCH_REPOSITORY
                and type(d['number']) is int and 1 <= d['number'] <= 2147483647
                and d['url'] == f"https://github.com/{RESEARCH_REPOSITORY}/discussions/{d['number']}",
                'ACTIVATION_DISCUSSION', name)
        require(isinstance(d['node_id'], str) and re.fullmatch(r'[A-Za-z0-9_+/=-]{1,256}', d['node_id']),
                'ACTIVATION_DISCUSSION', name)
        require(d['title'] == f"[{ident}] {q['title']}", 'ACTIVATION_TITLE', name)
        topic = by_id[q['parent_id']]
        section = by_id[topic['parent_id']]
        category = re.sub(r'^Section [0-9]+:\s*', '', section['title'])
        # The registered historical Section 12 title contains "Dependancy";
        # the existing Discussions category uses the corrected "Dependency".
        # Preserve the immutable source title, not a silent metadata correction.
        if section['id'] == 'COEX-S0012' and category == 'Power, Dependancy & Reciprocal Obligation':
            category = 'Power, Dependency & Reciprocal Obligation'
        require(d['category'] == category, 'ACTIVATION_CATEGORY', name)
        require(d['number'] not in numbers and d['node_id'] not in nodes,
                'ACTIVATION_DUPLICATE', name)
        numbers.add(d['number'])
        nodes.add(d['node_id'])


def load(root, *, production=False, allow_empty_base=False):
    root = safe_root(root)
    if production:
        require(not (root/MARKER).exists() and not (root/MARKER).is_symlink(),
                'FIXTURE_RELEASE', 'Fixture marker must not enter production validation')
    else:
        marker = strict_json(read_regular(root/MARKER), MARKER)
        require(marker == {'fixture_only': True} and marker['fixture_only'] is True,
                'FIXTURE_ONLY', 'Synthetic snapshot marker required')
        require(not allow_empty_base, 'FIXTURE_ONLY', 'Empty base exception is for production bootstrap only')
    files = scan(root)
    if LEDGER not in files:
        require(production and allow_empty_base and all(
            PurePosixPath(n).name == 'README.md' and PurePosixPath(n).parent.as_posix() in BASE_DIRS
            for n in files), 'MISSING_LEDGER', LEDGER)
        ledger = empty_ledger()
    else:
        ledger = strict_json(files[LEDGER], LEDGER)
    bundle = {'fixture_only': not production, 'entities': [], 'relationships': [], 'publications': [], 'methodologies': []}
    body_files = set()
    guidance = {}
    activations = {}
    for name, raw in sorted(files.items()):
        if name == LEDGER:
            continue
        if name.startswith('registry/activations/'):
            require(production and is_activation_path(name) and len(raw) <= 8192,
                    'ACTIVATION_PATH', name)
            activations[name] = strict_json(raw, name)
            continue
        path = PurePosixPath(name)
        if path.name == 'README.md' and path.parent.as_posix() in BASE_DIRS:
            continue
        if path.suffix == '.md':
            try:
                require(bool(raw.decode('utf-8').strip()), 'EMPTY_BODY', name)
            except UnicodeError as exc:
                raise LoadError('INVALID_UTF8', name) from exc
            if path.parent.as_posix() == GUIDANCE:
                match = re.fullmatch(r'research-methodology-v(.+)\.md', path.name)
                require(match is not None, 'GUIDANCE_PATH', name)
                version = match[1]
                try:
                    methodology_path(version)
                except ValueError as exc:
                    raise LoadError('GUIDANCE_PATH', name) from exc
                guidance[version] = name
            else:
                body_files.add(name)
            continue
        require(path.suffix == '.json', 'UNEXPECTED_FILE', name)
        r = strict_json(raw, name)
        group, expected = canonical_record(name, r)
        require(name == expected, 'RECORD_PATH', f'{name} expected {expected}')
        provenance = r.get('provenance')
        if not production:
            require(isinstance(provenance, list) and bool(provenance) and all(
                isinstance(x,dict) and x.get('kind') == 'synthetic' for x in provenance),
                'FIXTURE_ONLY', name + ': explicit synthetic provenance required')
        bundle[group].append(r)
    expected_bodies = set()
    own_bodies = {}
    for p in bundle['publications']:
        body = publication_paths(p['entity_id'],p['kind'],p['version'])[1].as_posix()
        require(p.get('body_path') == body, 'BODY_PATH_MISMATCH', body)
        require(body not in expected_bodies, 'DUPLICATE_BODY', body)
        expected_bodies.add(body)
        own_bodies[body] = (p['entity_id'],p['kind'])
    require(expected_bodies <= body_files, 'MISSING_BODY', ', '.join(sorted(expected_bodies-body_files))[:400])
    require(body_files <= expected_bodies, 'ORPHAN_BODY', ', '.join(sorted(body_files-expected_bodies))[:400])
    for r in bundle['entities']:
        if 'content_path' in r:
            cp = r['content_path']
            kind = 'opening' if r['type'] == 'research_question' else 'content'
            require(isinstance(cp,str) and own_bodies.get(cp) == (r['id'],kind),
                    'CONTENT_REFERENCE', r['id'] + ': content must reference its own matching publication')
    versions = {m['version'] for m in bundle['methodologies']}
    require(set(guidance)<=versions, 'ORPHAN_GUIDANCE', str(set(guidance)-versions))
    # Validate the shape before accessing the ledger/record fields.
    issues = validate(bundle,root,release=production)
    if issues:
        raise LoadError(issues[0][0], '\n'.join(f'{code}: {detail}' for code,detail in issues))
    try:
        match_registry(ledger,bundle['entities']+bundle['relationships'])
        require(all((e['origin']['kind']!='synthetic') if production else
                    (e['origin']['kind']=='synthetic') for e in ledger['allocations'].values()),
                'SYNTHETIC_PROVENANCE' if production else 'FIXTURE_ONLY', 'Ledger origin incompatible with validation mode')
    except IdentityError as exc:
        raise LoadError(exc.code,str(exc)) from exc
    hashes = {name:hashlib.sha256(raw).hexdigest() for name,raw in sorted(files.items())}
    digest = hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    check_activations(activations, bundle["entities"], hashes)
    return Snapshot(bundle,ledger,hashes,digest,activations)

def verify_history(base, candidate, expected_base_digest):
    require(base.digest == expected_base_digest,'STALE_SNAPSHOT','Trusted base fingerprint changed')
    try:
        verify_transition(base.ledger,candidate.ledger,
                          base.bundle['entities']+base.bundle['relationships'],
                          candidate.bundle['entities']+candidate.bundle['relationships'],
                          ledger_digest(base.ledger))
    except IdentityError as exc:
        raise LoadError(exc.code,str(exc)) from exc
    for name in base.activations:
        require(candidate.files.get(name) == base.files[name],
                'HISTORICAL_ACTIVATION_CHANGED', name)
    # Preserve accepted revision definitions and content. Withdrawal/redaction
    # requires a separately approved policy; this demonstration is conservative.
    for p in base.bundle['publications']:
        if p['publication_state'] in ('approved','published','withdrawn'):
            paths = publication_paths(p['entity_id'],p['kind'],p['version'])
            for path in paths:
                name = path.as_posix()
                require(candidate.files.get(name)==base.files[name],'HISTORICAL_REVISION_CHANGED',name)
    for m in base.bundle['methodologies']:
        if m['publication_state'] in ('approved','published','withdrawn'):
            name = methodology_path(m['version']).as_posix()
            require(candidate.files.get(name)==base.files[name],'HISTORICAL_METHOD_CHANGED',name)
            guide=f'{GUIDANCE}/research-methodology-v{m["version"]}.md'
            if guide in base.files:
                require(candidate.files.get(guide)==base.files[guide],'HISTORICAL_GUIDANCE_CHANGED',guide)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--trusted-base',type=Path)
    p.add_argument('--base-digest')
    a=p.parse_args()
    if bool(a.trusted_base)!=bool(a.base_digest):
        p.error('--trusted-base and --base-digest must be supplied together')
    try:
        result=load(a.root)
        if a.trusted_base:
            verify_history(load(a.trusted_base),result,a.base_digest)
        print('PASS — synthetic canonical snapshot:',{k:len(v) for k,v in result.bundle.items() if isinstance(v,list)})
        print('Snapshot SHA-256:',result.digest)
        print('History:', 'verified against supplied trusted snapshot' if a.trusted_base else 'not checked (no trusted base supplied)')
    except (LoadError, OSError, ValueError) as exc:
        print('FAIL —',exc)
        return 1
    return 0

if __name__=='__main__':
    raise SystemExit(main())
