"""Storage path checks only. All identities here are fictional test values."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from storage_paths import bucket, entity_path, relationship_path, publication_paths, methodology_path

results = []
def check(name, fn):
    try:
        fn()
        results.append((name, True))
    except Exception as e:
        print(f'{type(e).__name__}: {e}')
        results.append((name, False))
def equal(a,b):
    assert str(a) == b, (str(a),b)
def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('expected rejection')

check('First 500-ID block',lambda:equal(bucket('COEX-Q0001'),'0001-0500'))
check('Last ID in block',lambda:equal(bucket('COEX-Q0500'),'0001-0500'))
check('Next block boundary',lambda:equal(bucket('COEX-Q0501'),'0501-1000'))
check('Expanded ID width',lambda:equal(bucket('COEX-Q10001'),'10001-10500'))
check('Question path',lambda:equal(entity_path('research_question','COEX-Q9501'),'registry/questions/9501-10000/COEX-Q9501.json'))
check('Lexikon and source paths use shared resource directories',lambda:(equal(entity_path('lexikon_term','COEX-LX9001'),'lexikon/terms/9001-9500/COEX-LX9001.json'),equal(entity_path('bibliographic_source','COEX-B9001'),'corpus/references/9001-9500/COEX-B9001.json')))
check('Relationship path',lambda:equal(relationship_path('COEX-E9001'),'registry/relationships/9001-9500/COEX-E9001.json'))
check('Opening metadata and Markdown share revision stem',lambda:tuple(equal(p,s) for p,s in zip(publication_paths('COEX-Q9001','opening',1),('research/COEX-Q/9001-9500/COEX-Q9001/opening-v001.json','research/COEX-Q/9001-9500/COEX-Q9001/opening-v001.md'))))
check('Second synthesis retained separately',lambda:equal(publication_paths('COEX-Q9001','synthesis',2)[1],'research/COEX-Q/9001-9500/COEX-Q9001/synthesis-v002.md'))
check('Non-question versioned body',lambda:equal(publication_paths('COEX-T9001','content',1)[1],'research/COEX-T/9001-9500/COEX-T9001/content-v001.md'))
check('Version above 999 expands without renaming earlier items',lambda:equal(publication_paths('COEX-Q9001','opening',1000)[1],'research/COEX-Q/9001-9500/COEX-Q9001/opening-v1000.md'))
check('Literal methodology version',lambda:equal(methodology_path('0.11-synthetic'),'methodology/versions/0.11-synthetic.json'))
check('Reject zero and excess leading zeros',lambda:(reject(lambda:bucket('COEX-Q0000')),reject(lambda:bucket('COEX-Q09001'))))
check('Reject mismatched entity prefix',lambda:reject(lambda:entity_path('section','COEX-Q9001')))
check('Reject relationship as publication',lambda:reject(lambda:publication_paths('COEX-E9001','content',1)))
check('Reject non-question synthesis',lambda:reject(lambda:publication_paths('COEX-T9001','synthesis',1)))
check('Reject version zero and non-integer versions',lambda:(reject(lambda:publication_paths('COEX-Q9001','opening',0)),reject(lambda:publication_paths('COEX-Q9001','opening',True))))
check('Reject unsafe path-like ID and methodology version',lambda:(reject(lambda:bucket('../COEX-Q9001')),reject(lambda:methodology_path('../0.11'))))
def fixture_paths():
    b=json.loads((ROOT/'tests/fixtures/valid-bundle.json').read_text())
    paths=[entity_path(r['type'],r['id']) for r in b['entities']]
    paths.extend(relationship_path(r['id']) for r in b['relationships'])
    for p in b['publications']:
        paths.extend(publication_paths(p['entity_id'],p['kind'],p['version']))
    paths.extend(methodology_path(m['version']) for m in b['methodologies'])
    assert len(paths) == len(set(paths))
    assert all(not p.is_absolute() and '..' not in p.parts for p in paths)
check('All synthetic fixture records resolve to distinct, safe paths',fixture_paths)
def inventory_scale():
    from collections import Counter
    paths = [entity_path('research_question', f'COEX-Q{n:04d}') for n in range(1, 8579)]
    groups = Counter(p.parent for p in paths)
    assert len(paths) == len(set(paths)) == 8578
    assert len(groups) == 18 and max(groups.values()) == 500
check('8,578 hypothetical question paths distribute into 18 bounded ranges',inventory_scale)

for name,passed in results:
    print(('PASS' if passed else 'FAIL')+' | '+name)
print(f'{sum(x[1] for x in results)}/{len(results)} storage path tests passed')
raise SystemExit(not all(x[1] for x in results))
