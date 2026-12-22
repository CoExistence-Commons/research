"""Deterministic canonical path functions; no writes, allocation, or import."""
import json
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = json.loads((ROOT / 'config/storage-layout.json').read_text(encoding='utf-8'))
PREFIXES = LAYOUT['entity_prefixes']
DIRS = LAYOUT['entity_directories']
BUCKET = LAYOUT['bucket_size']
ID_RE = re.compile(r'COEX-(LX|[PSTQABCE])([0-9]{4,})')
METHOD_RE = re.compile(r'[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:-[A-Za-z0-9.-]+)?')

def id_parts(identifier):
    """Reject noncanonical permanent IDs; never infer or allocate an ID."""
    if not isinstance(identifier, str):
        raise ValueError('identifier must be a string')
    match = ID_RE.fullmatch(identifier)
    if not match:
        raise ValueError('invalid identifier format')
    prefix, digits = match.groups()
    number = int(digits)
    if number <= 0 or digits != f'{number:04d}':
        raise ValueError('noncanonical identifier')
    return prefix, number

def bucket(identifier):
    _, number = id_parts(identifier)
    start = (number - 1) // BUCKET * BUCKET + 1
    return f'{start:04d}-{start + BUCKET - 1:04d}'

def entity_path(kind, identifier):
    prefix, _ = id_parts(identifier)
    if kind not in PREFIXES or PREFIXES[kind] != prefix:
        raise ValueError('entity kind and ID prefix must match')
    return PurePosixPath(LAYOUT['record_path_template'].format(
        directory=DIRS[kind], range=bucket(identifier), id=identifier))

def relationship_path(identifier):
    prefix, _ = id_parts(identifier)
    if prefix != LAYOUT['relationship_prefix']:
        raise ValueError('relationship ID must use the E prefix')
    return PurePosixPath(LAYOUT['record_path_template'].format(
        directory=LAYOUT['relationship_directory'], range=bucket(identifier), id=identifier))

def publication_paths(identifier, kind, version):
    prefix, _ = id_parts(identifier)
    if prefix not in PREFIXES.values():
        raise ValueError('publication requires an entity ID')
    if kind not in ('opening', 'synthesis', 'content', 'context', 'scenario'):
        raise ValueError('invalid publication kind')
    if kind in ('opening', 'synthesis', 'scenario') and prefix != 'Q':
        raise ValueError('opening, synthesis and scenario require a question ID')
    if kind == 'context' and prefix not in ('S', 'T'):
        raise ValueError('context requires a section or subtopic ID')
    if type(version) is not int or version < 1:
        raise ValueError('version must be a positive integer')
    stem = LAYOUT['publication_path_template'].format(
        prefix=prefix, range=bucket(identifier), id=identifier, kind=kind,
        version=f'{version:03d}')
    return PurePosixPath(stem + '.json'), PurePosixPath(stem + '.md')

def methodology_path(version):
    if not isinstance(version, str) or not METHOD_RE.fullmatch(version):
        raise ValueError('invalid methodology version')
    return PurePosixPath(LAYOUT['methodology_path_template'].format(version=version))


def activation_path(identifier):
    """An immutable first activation overlay; later transitions need a new gate."""
    prefix, _ = id_parts(identifier)
    if prefix != 'Q':
        raise ValueError('activation requires a research question ID')
    return PurePosixPath(f'registry/activations/{bucket(identifier)}/{identifier}/activation-v001.json')


def is_activation_path(name):
    match = re.fullmatch(r'registry/activations/[^/]+/(COEX-Q[0-9]{4,})/activation-v001\.json', name)
    if not match:
        return False
    try:
        return name == activation_path(match[1]).as_posix()
    except ValueError:
        return False
