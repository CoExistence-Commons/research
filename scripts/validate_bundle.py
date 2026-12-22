"""Stage 2 demonstration validator. Validates a normalized JSON bundle, not a live repository."""
import argparse
import collections
from datetime import datetime
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    'entities': 'research-entity.schema.json',
    'relationships': 'relationship.schema.json',
    'publications': 'publication.schema.json',
    'methodologies': 'methodology.schema.json',
}
INQUIRIES={'collection','section','subtopic','research_question'}
PROPOSITIONS={'claim','argument'}
RATIONALE_ORIGIN=INQUIRIES|PROPOSITIONS
SOURCE=PROPOSITIONS|{'bibliographic_source'}
BASE_LENSES={f'L{i:02d}' for i in range(1,8)}
BASE_FACTORS={f'F{i}' for i in range(1,41)}
BASE_PRINCIPLES={'AP-RCP','AP-DIF','AP-REV'}
PARENT={'section':'collection','subtopic':'section','research_question':'subtopic'}
RELEASED={'approved','published'}
SYMMETRIC={'relates_to','contradicts'}

def validate(bundle, content_root, release=False):
    # Release flag exercises additional validation; does not authorize or perform publication.
    problems=[]
    def err(code,message): problems.append((code,message))
    if not isinstance(bundle,dict):
        return [('BUNDLE','Expected JSON object')]
    expected={'fixture_only','entities','relationships','publications','methodologies'}
    if set(bundle)!=expected or type(bundle.get('fixture_only')) is not bool:
        return [('BUNDLE','Bundle must have fixture_only and the four arrays')]
    if release and bundle['fixture_only']:
        err('FIXTURE_RELEASE','Synthetic fixture must never enter production release')
    if not release and not bundle['fixture_only']:
        err('DEMO_ONLY','This prototype only accepts synthetic data in demonstration mode')
    for key, schema_name in SCHEMAS.items():
        records=bundle[key]
        if not isinstance(records,list):
            err('BUNDLE',key+' must be an array');continue
        schema=json.loads((ROOT/'schemas'/schema_name).read_text())
        validator=Draft202012Validator(schema,format_checker=FormatChecker())
        for i,record in enumerate(records):
            for issue in validator.iter_errors(record):
                # For oneOf schemas, show candidate error for matching record type when available.
                detail=issue
                if key=='entities' and issue.context and isinstance(record,dict):
                    matching=[]
                    for sub in schema['oneOf']:
                        if sub['properties']['type'].get('const')==record.get('type'):
                            matching=list(Draft202012Validator(sub,format_checker=FormatChecker()).iter_errors(record))
                            break
                    if matching: detail=matching[0]
                where='/'.join(map(str,detail.absolute_path))
                err('SCHEMA',f'{key}[{i}] {where}: {detail.message}')
    if any(code in ('SCHEMA','BUNDLE') for code,_ in problems):
        return problems  # structural errors are enough; no graph analysis of malformed records
    entities=bundle['entities'];edges=bundle['relationships'];pubs=bundle['publications'];methods=bundle['methodologies']
    by_id={}
    for record in entities+edges:
        key=record['id']
        if key in by_id:err('DUPLICATE_ID',key)
        by_id[key]=record
        digits=re.search(r'[0-9]+$',key).group()
        if int(digits)<=0:err('ZERO_ID',key)
        elif digits!=f'{int(digits):04d}':err('NONCANONICAL_ID_WIDTH',key)
    if any(code=='DUPLICATE_ID' for code,_ in problems):return problems
    def entity_type(id):
        return by_id[id]['type'] if id in by_id else None
    def unique(values,code,label):
        for item,count in collections.Counter(values).items():
            if count>1:err(code,f'{label}: {item}')
    methods_by_version={}
    for m in methods:
        if m['version'] in methods_by_version:err('DUPLICATE_METHOD_VERSION',m['version'])
        methods_by_version[m['version']]=m
        for key,base in [('lenses',BASE_LENSES),('factors',BASE_FACTORS),('principles',BASE_PRINCIPLES)]:
            ids=[x['id'] for x in m[key]]
            unique(ids,'DUPLICATE_METHOD_ID',m['version']+'/'+key)
            if release and m['publication_state'] in RELEASED and not base.issubset(ids):
                err('METHOD_BASELINE_INCOMPLETE',f"{m['version']} missing {sorted(base-set(ids))}")
    factor_ids={f['id'] for m in methods for f in m['factors']}
    sibling_keys=[];discussion_keys=[];nodes=[];permalinks=[];repos=[];public_paths=[];doi_keys=[]
    legacy_keys=[]
    for r in entities:
        kind=r['type'];rid=r['id']
        if kind in PARENT:
            parent=r['parent_id']
            if entity_type(parent)!=PARENT[kind]:err('BAD_PARENT',f'{rid}: {parent} expected {PARENT[kind]}')
            if r['lifecycle']!='retired':
                sibling_keys.append((parent,r['order']))
        elif kind=='collection' and r['lifecycle']!='retired':sibling_keys.append(('root',r['order']))
        if 'public_path' in r:
            public_paths.append(r['public_path'])
            if r['public_path']!=f'/research/{rid}/':err('PATH_ID_MISMATCH',rid)
        for a in r.get('legacy_refs',[]):
            if a['kind'] in ('url','post_id'):
                legacy_keys.append((a['system'],a['kind'],a['value']))
        if kind=='research_question' and r['discussion']:
            d=r['discussion']
            repo=(d['owner'].lower(),d['repository'].lower())
            expected_url=f"https://github.com/{d['owner']}/{d['repository']}/discussions/{d['number']}"
            if d['permalink'].lower()!=expected_url.lower():err('DISCUSSION_URL_MISMATCH',rid)
            discussion_keys.append((*repo,d['number']))
            nodes.append(d['node_id']);permalinks.append(d['permalink'].lower());repos.append(repo)
        if kind=='lexikon_term':
            unique([s['sense_key'] for s in r['definitions']],'DUPLICATE_SENSE',rid)
        if kind=='bibliographic_source' and 'doi' in r:doi_keys.append(r['doi'].lower())
        if kind in PROPOSITIONS and entity_type(r['home_question_id'])!='research_question':err('BAD_HOME_QUESTION',rid)
        if r['publication_state']=='published' and kind in PARENT:
            if r['parent_id'] in by_id and by_id[r['parent_id']]['publication_state']!='published':
                err('UNPUBLISHED_PARENT',rid)
    unique(sibling_keys,'DUPLICATE_SIBLING_ORDER','live siblings')
    unique(discussion_keys,'DUPLICATE_DISCUSSION','mapping')
    unique(nodes,'DUPLICATE_DISCUSSION_NODE','mapping')
    unique(permalinks,'DUPLICATE_DISCUSSION_URL','mapping')
    unique(public_paths,'DUPLICATE_PUBLIC_PATH','route')
    unique(legacy_keys,'DUPLICATE_LEGACY_REFERENCE','source identity')
    unique(doi_keys,'DUPLICATE_DOI','corpus review')
    if len(set(repos))>1:err('MULTIPLE_DISCUSSION_REPOS','Canonical question discussions must use the one designated repository')
    # Explicit cycle check, even though kind-specific parent rules should prevent most cycles.
    for r in entities:
        seen=set();cur=r
        while cur and 'parent_id' in cur:
            if cur['id'] in seen:
                err('STRUCTURAL_CYCLE',r['id']);break
            seen.add(cur['id']);cur=by_id.get(cur['parent_id'])
    # Intellectual relationships can be cyclic. Validate only semantics of the selected edge.
    symmetric=[];directed=[];lineage=collections.defaultdict(set)
    for e in edges:
        rid=e['id'];a=e['from'];b=e['to'];kind=e['relationship']
        ak=entity_type(a);bk=entity_type(b)
        if not ak and a in factor_ids:ak='factor'
        if not bk and b in factor_ids:bk='factor'
        if not ak or not bk:err('DANGLING_EDGE',f'{rid}: {a} -> {b}');continue
        if a==b:err('SELF_EDGE',rid);continue
        if a==rid or b==rid:err('SELF_REFERENTIAL_EDGE',rid)
        nonedge=INQUIRIES|PROPOSITIONS|{'bibliographic_source','lexikon_term','factor'}
        okay={
            'relates_to':ak in nonedge and bk in nonedge,
            'depends_on':ak in RATIONALE_ORIGIN and bk in RATIONALE_ORIGIN,
            'raises':ak in RATIONALE_ORIGIN and bk=='research_question',
            'extends':ak in RATIONALE_ORIGIN and bk in RATIONALE_ORIGIN,
            'has_implications_for':ak in RATIONALE_ORIGIN and bk in RATIONALE_ORIGIN,
            'supersedes':ak==bk and ak in nonedge-{'factor'},
            'supports':ak in SOURCE and bk in PROPOSITIONS,
            'challenges':ak in SOURCE and bk in PROPOSITIONS,
            'qualifies':ak in PROPOSITIONS and bk in PROPOSITIONS|{'relationship'},
            'contradicts':ak==bk=='claim',
            'references_term':ak in nonedge-{'factor'} and bk=='lexikon_term',
            'applies_factor':ak in RATIONALE_ORIGIN and bk=='factor',
            'cites':ak in RATIONALE_ORIGIN|{'lexikon_term'} and bk=='bibliographic_source',
            'addresses':ak in PROPOSITIONS and bk=='research_question'
        }[kind]
        if not okay:err('EDGE_ENDPOINT_TYPE',f'{rid}: {ak} {kind} {bk}')
        if kind in SYMMETRIC:symmetric.append((kind,*sorted([a,b])))
        else:directed.append((kind,a,b,e.get('citation_locator',''),e.get('target_sense_key',''),e.get('methodology_version',''),tuple(e.get('conditions',[])),e['rationale']))
        if 'target_sense_key' in e:
            if bk!='lexikon_term' or e['target_sense_key'] not in {x['sense_key'] for x in by_id[b]['definitions']}:
                err('INVALID_SENSE_TARGET',rid)
        if kind=='applies_factor':
            m=methods_by_version.get(e['methodology_version'])
            if not m or b not in {f['id'] for f in m['factors']}:err('UNKNOWN_FACTOR_VERSION',rid)
        if kind=='supersedes':
            lineage[a].add(b)
            if b in by_id and by_id[b].get('lifecycle')!='retired':
                err('SUPERSEDES_LIVE_ENTITY',rid)
        if e['publication_state']=='published':
            if any(x in by_id and by_id[x]['publication_state']!='published' for x in [a,b]):
                err('UNPUBLISHED_EDGE_ENDPOINT',rid)
    # Replacement lineage is not an ordinary intellectual association. It must be acyclic.
    color={}
    def check_lineage(node):
        if color.get(node)==1:
            err('LINEAGE_CYCLE',node);return
        if color.get(node)==2:return
        color[node]=1
        for dest in lineage.get(node,()):check_lineage(dest)
        color[node]=2
    for node in list(lineage):check_lineage(node)
    unique(symmetric,'DUPLICATE_SYMMETRIC_EDGE','store once')
    unique(directed,'DUPLICATE_EDGE','same endpoints/rationale/conditions')
    # Publication revisions are separate from entity IDs, ordered within each entity/kind.
    groups=collections.defaultdict(list)
    content_root=Path(content_root).resolve()
    def check_path(path):
        full=(content_root/path).resolve()
        if not full.is_relative_to(content_root) or not full.is_file():
            err('BODY_PATH',path)
        elif not full.read_text(encoding='utf-8').strip():
            err('EMPTY_BODY',path)
    for r in entities:
        if 'content_path' in r: check_path(r['content_path'])
    for p in pubs:
        rid=p['entity_id'];kind=p['kind'];version=p['version']
        groups[(rid,kind)].append(p)
        if entity_type(rid) not in INQUIRIES|PROPOSITIONS|{'bibliographic_source','lexikon_term'}:
            err('UNKNOWN_PUBLICATION_ENTITY',rid)
        if kind in ('opening','synthesis','scenario') and entity_type(rid)!='research_question':
            err('PUBLICATION_KIND',f'{rid} {kind}')
        if kind=='context' and entity_type(rid) not in ('section','subtopic'):
            err('PUBLICATION_KIND',f'{rid} {kind}')
        if p['publication_state']=='published' and rid in by_id and by_id[rid]['publication_state'] not in ('published','withdrawn'):
            err('UNPUBLISHED_PUBLICATION_ENTITY',rid)
        check_path(p['body_path'])
        if 'approved_at' in p and datetime.fromisoformat(p['approved_at'].replace('Z','+00:00'))<datetime.fromisoformat(p['created_at'].replace('Z','+00:00')):err('APPROVAL_CHRONOLOGY',rid)
        if 'published_at' in p and 'approved_at' in p and datetime.fromisoformat(p['published_at'].replace('Z','+00:00'))<datetime.fromisoformat(p['approved_at'].replace('Z','+00:00')):err('PUBLICATION_CHRONOLOGY',rid)
        for x in p.get('related_record_ids',[]):
            if x not in by_id:err('UNKNOWN_PUBLICATION_REFERENCE',x)
        if kind=='synthesis':
            m=methods_by_version.get(p['methodology_version'])
            if not m:err('UNKNOWN_METHODOLOGY',rid);continue
            lens=[x['lens_id'] for x in p.get('lens_assessments',[])]
            expected={x['id'] for x in m['lenses']}
            unique(lens,'DUPLICATE_LENS_ASSESSMENT',rid)
            if not set(lens)<=expected:err('UNKNOWN_LENS_REFERENCE',f'{rid}: {sorted(set(lens)-expected)}')
            for k,list_key,item_key in [('factors','factor_assessments','factor_id'),('principles','principle_assessments','principle_id')]:
                expected={x['id'] for x in m[k]}
                ids=[x[item_key] for x in p.get(list_key,[])]
                unique(ids,'DUPLICATE_METHOD_ASSESSMENT',rid)
                if not set(ids)<=expected:err('UNKNOWN_METHOD_REFERENCE',rid)
            if p['publication_state'] in RELEASED and m['publication_state'] not in RELEASED:
                err('UNAPPROVED_METHODOLOGY',rid)
    for key,versions in groups.items():
        numbers=[p['version'] for p in versions]
        unique(numbers,'DUPLICATE_PUBLICATION_VERSION',str(key))
        if sorted(numbers)!=list(range(1,len(numbers)+1)):err('VERSION_GAP',str(key))
        for p in versions:
            if p['previous_version']!=(None if p['version']==1 else p['version']-1):err('BAD_PREVIOUS_VERSION',str(key))
    for r in entities:
        if r['type']!='research_question':continue
        rid=r['id']
        openings=[p for p in groups.get((rid,'opening'),[]) if p['publication_state']=='published']
        syntheses=[p for p in groups.get((rid,'synthesis'),[]) if p['publication_state']=='published']
        if r['publication_state']=='published' and not openings:err('MISSING_APPROVED_OPENING',rid)
        if r['synthesis_status'] in ('published','review_required') and not syntheses:err('MISSING_PUBLISHED_SYNTHESIS',rid)
        if r['synthesis_status']=='none' and syntheses:err('UNEXPECTED_PUBLISHED_SYNTHESIS',rid)
    if release:
        def contains_synthetic(value):
            if isinstance(value,dict):
                return value.get('kind')=='synthetic' or any(contains_synthetic(v) for v in value.values())
            if isinstance(value,list):return any(contains_synthetic(v) for v in value)
            return False
        if contains_synthetic(bundle):err('SYNTHETIC_PROVENANCE','Synthetic record cannot be released')
        # Data in a public Git repository is public regardless of generator filters.
        for r in entities+edges+pubs+methods:
            if r['publication_state']=='draft' or r['rights']['clearance']!='cleared':
                err('UNSAFE_PUBLIC_REPO_STATE',r.get('id',r.get('entity_id',r.get('version'))))
    return problems

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('bundle',type=Path)
    ap.add_argument('--content-root',type=Path)
    ap.add_argument('--release',action='store_true',help='Exercise additional release checks; never publishes')
    args=ap.parse_args()
    issues=validate(json.loads(args.bundle.read_text()),args.content_root or args.bundle.parent,args.release)
    for code,message in issues:print(f'{code}: {message}')
    print(f'{len(issues)} validation issue(s)' if issues else 'PASS — schema and bundle integrity checks')
    return bool(issues)

if __name__=='__main__':raise SystemExit(main())
