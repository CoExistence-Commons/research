"""Pure planning and historical validation; no writes, Git calls, or live allocation.

A caller must use the trusted previous registry/ledger and commit approved records
with their candidate ledger together. This module cannot make editorial decisions.
"""
from copy import deepcopy
import hashlib
import json
from storage_paths import PREFIXES, LAYOUT, id_parts

KINDS = {**PREFIXES, 'relationship': LAYOUT['relationship_prefix']}
ORIGIN_KINDS = {'synthetic','wordpress','google_docs','discussion','editorial','external_reference'}

class IdentityError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(f'{code}: {detail}')

def require(ok, code, detail):
    if not ok:
        raise IdentityError(code, detail)

def empty_ledger():
    """Prepare an uncommitted empty ledger in memory; no IDs allocated."""
    return {
        'schema_version':'1.0',
        'next_sequence':{p:1 for p in sorted(KINDS.values())},
        'allocations':{}
    }

def origin_key(origin):
    require(isinstance(origin,dict) and set(origin)=={'kind','locator'},
            'ORIGIN_SHAPE','registration origin requires kind and locator')
    require(isinstance(origin['kind'],str) and origin['kind'] in ORIGIN_KINDS,
            'ORIGIN_KIND','unknown registration origin')
    locator=origin['locator']
    require(isinstance(locator,str) and bool(locator.strip()) and locator==locator.strip()
            and not any(ord(c)<32 or ord(c)==127 for c in locator),
            'ORIGIN_LOCATOR','expected nonblank, exact locator without control characters')
    return origin['kind'],locator

def parse_id(identifier):
    try:
        return id_parts(identifier)
    except (ValueError,TypeError) as exc:
        raise IdentityError('ID_FORMAT',str(exc)) from exc

def validate_ledger(ledger):
    require(isinstance(ledger,dict) and set(ledger)=={'schema_version','next_sequence','allocations'}
            and ledger['schema_version']=='1.0','LEDGER_SHAPE','expected v1.0 allocation ledger')
    counters=ledger['next_sequence']; entries=ledger['allocations']
    require(isinstance(counters,dict) and set(counters)==set(KINDS.values()),
            'COUNTERS','one counter for each prefix is required')
    require(isinstance(entries,dict),'LEDGER_SHAPE','allocations must be a map')
    numbers={p:[] for p in counters}; origins=set()
    for identifier,entry in entries.items():
        prefix,n=parse_id(identifier)
        require(isinstance(entry,dict) and set(entry)=={'kind','origin','status'},
                'ENTRY_SHAPE',identifier)
        require(isinstance(entry['kind'],str) and KINDS.get(entry['kind'])==prefix,
                'TYPE_PREFIX',identifier)
        require(entry['status'] in ('registered','retired'),'ENTRY_STATUS',identifier)
        key=origin_key(entry['origin'])
        require(key not in origins,'DUPLICATE_ORIGIN',str(key))
        origins.add(key)
        numbers[prefix].append(n)
    for prefix,counter in counters.items():
        require(type(counter) is int and counter>=1,'COUNTER_VALUE',prefix)
        seq=sorted(numbers[prefix])
        # Check gaps without constructing a potentially enormous range/list.
        require(all(number==i for i,number in enumerate(seq,1)),'ALLOCATION_GAP',prefix)
        require(counter==len(seq)+1,'COUNTER_MISMATCH',prefix)
    return None

def ledger_digest(ledger):
    validate_ledger(ledger)
    encoded=json.dumps(ledger,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()

def plan_allocations(base, requests):
    """Allocate sequential IDs in a candidate only, in reviewed request order.

    Each request is {'kind': entity kind, 'origin': {'kind':..., 'locator':...}}.
    The origin must uniquely identify the approved source/registration decision,
    not the title or a guessed legacy number. No candidate is written to disk.
    """
    base_hash=ledger_digest(base)
    require(isinstance(requests,list),'REQUESTS','expected a list of requests')
    candidate=deepcopy(base); assigned=[]
    seen={origin_key(x['origin']) for x in candidate['allocations'].values()}
    for request in requests:
        require(isinstance(request,dict) and set(request)=={'kind','origin'},
                'REQUEST_SHAPE','expected kind and origin')
        kind=request['kind']
        require(isinstance(kind,str) and kind in KINDS,'UNKNOWN_KIND',str(kind))
        key=origin_key(request['origin'])
        require(key not in seen,'DUPLICATE_ORIGIN',str(key))
        seen.add(key)
        prefix=KINDS[kind]; number=candidate['next_sequence'][prefix]
        identifier=f'COEX-{prefix}{number:04d}'
        require(identifier not in candidate['allocations'],'ID_COLLISION',identifier)
        candidate['allocations'][identifier]={'kind':kind,'origin':deepcopy(request['origin']),
                                              'status':'registered'}
        candidate['next_sequence'][prefix]=number+1
        assigned.append(identifier)
    validate_ledger(candidate)
    return {'base_digest':base_hash,'candidate':candidate,'assigned_ids':assigned}

def plan_retirement(base, identifier):
    """Retain the allocation and increment no counter."""
    validate_ledger(base)
    parse_id(identifier)
    require(identifier in base['allocations'],'UNKNOWN_ID',str(identifier))
    candidate=deepcopy(base)
    require(candidate['allocations'][identifier]['status']=='registered',
            'ALREADY_RETIRED',identifier)
    candidate['allocations'][identifier]['status']='retired'
    return candidate

def registry_index(records):
    require(isinstance(records,list),'REGISTRY_SHAPE','expected full entity/relationship record list')
    index={}
    for record in records:
        require(isinstance(record,dict) and 'id' in record and 'type' in record,
                'RECORD_SHAPE','expected an ID and type')
        identifier=record['id']; prefix,_=parse_id(identifier)
        kind=record['type']
        require(isinstance(kind,str) and KINDS.get(kind)==prefix,'TYPE_PREFIX',identifier)
        require(identifier not in index,'DUPLICATE_RECORD',identifier)
        index[identifier]=record
    return index

def match_registry(ledger, records):
    """Cross-check ledger allocations against full canonical record metadata.

    This is an identity check, not a replacement for schema/graph/rights validation.
    """
    validate_ledger(ledger)
    index=registry_index(records)
    entries=ledger['allocations']
    require(set(index)==set(entries),'REGISTRY_LEDGER_MISMATCH',
            f'missing records={sorted(set(entries)-set(index))[:10]}; unallocated={sorted(set(index)-set(entries))[:10]}')
    for identifier,record in index.items():
        entry=entries[identifier]
        require(record['type']==entry['kind'],'TYPE_CHANGED',identifier)
        provenance=record.get('provenance',[])
        require(isinstance(provenance,list) and any(
            isinstance(x,dict) and x.get('kind')==entry['origin']['kind']
            and x.get('locator')==entry['origin']['locator'] for x in provenance),
            'ORIGIN_NOT_PRESERVED',identifier)
        if record['type']=='relationship':
            # Publication withdrawal can be temporary, but a retired edge may not return.
            require(entry['status']!='retired' or record.get('publication_state')=='withdrawn',
                    'RETIRED_EDGE_NOT_WITHDRAWN',identifier)
        else:
            lifecycle=record.get('lifecycle')
            require(lifecycle in ('planned','active','retired'),'RECORD_LIFECYCLE',identifier)
            require((lifecycle=='retired')==(entry['status']=='retired'),'RETIREMENT_MISMATCH',identifier)
    return index

def legacy_keys(record):
    refs=record.get('legacy_refs',[])
    require(isinstance(refs,list),'LEGACY_SHAPE',record['id'])
    result=set()
    for ref in refs:
        require(isinstance(ref,dict) and all(isinstance(ref.get(k),str)
                    for k in ('system','kind','value')),'LEGACY_SHAPE',record['id'])
        result.add((ref['system'],ref['kind'],ref['value']))
    return result

def verify_transition(trusted_base, candidate, base_records, candidate_records, expected_base_digest):
    """Fail closed on stale state, deletions, recycling, and historical substitutions.

    Caller supplies the trusted current main ledger and corresponding full registry.
    Independent schema and referential checks remain required.
    """
    require(ledger_digest(trusted_base)==expected_base_digest,'STALE_BASE',
            'rebuild allocation plan from current trusted ledger')
    before=match_registry(trusted_base,base_records)
    after=match_registry(candidate,candidate_records)
    old=trusted_base['allocations']; new=candidate['allocations']
    require(set(old)<=set(new),'ALLOCATION_REMOVED','previously allocated IDs cannot disappear')
    for identifier,entry in old.items():
        replacement=new[identifier]
        require(entry['kind']==replacement['kind'] and entry['origin']==replacement['origin'],
                'ALLOCATION_REASSIGNED',identifier)
        require(entry['status']!='retired' or replacement['status']=='retired','REACTIVATION',identifier)
        prev=before[identifier]; cur=after[identifier]
        require(legacy_keys(prev)<=legacy_keys(cur),'LEGACY_REF_REMOVED',identifier)
        if 'public_path' in prev:
            require(prev['public_path']==cur.get('public_path'),'PUBLIC_PATH_CHANGED',identifier)
        if prev.get('discussion') is not None:
            require(prev['discussion']==cur.get('discussion'),'DISCUSSION_CHANGED',identifier)
        if prev['type']=='relationship':
            fields=('from','to','relationship','target_sense_key','methodology_version')
            require(all(prev.get(k)==cur.get(k) for k in fields),'EDGE_REASSIGNED',identifier)
        elif prev.get('lifecycle')=='active':
            require(cur.get('lifecycle')!='planned','LIFECYCLE_REGRESSION',identifier)
    return None
