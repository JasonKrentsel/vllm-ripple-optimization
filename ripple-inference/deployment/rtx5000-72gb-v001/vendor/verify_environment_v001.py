"""Verify a fresh venv against recorded distribution text hashes; stdlib only.

Does not import installed packages, initialize CUDA, install, or modify the venv.
"""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys


def canon(name):
    return re.sub(r'[-_.]+', '-', name).lower()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def within(path, parent):
    return path.resolve().is_relative_to(parent.resolve())


def inspect_distribution(dist, prefix):
    name = dist.metadata.get('Name')
    if not name:
        raise ValueError('Distribution lacks a Name metadata field')
    root = Path(dist.locate_file('')).resolve()
    if not within(root, prefix):
        raise ValueError(f'Distribution {name} is outside expected venv: {root}')
    row = {'name': canon(name), 'display_name': name, 'version': dist.version,
           'distribution_root': str(root), 'metadata': {}}
    files = list(dist.files or [])
    for filename in ('WHEEL', 'METADATA'):
        content = dist.read_text(filename)
        if content is None:
            raise ValueError(f'Distribution {name} lacks {filename}')
        members = [member for member in files
                   if len(member.parts) == 2 and member.name == filename
                   and member.parent.name.endswith('.dist-info')]
        if len(members) != 1:
            raise ValueError(f'Distribution {name} has ambiguous/missing {filename} file record')
        path = Path(dist.locate_file(members[0])).resolve()
        if not within(path, prefix):
            raise ValueError(f'Distribution {name} metadata escapes expected venv: {path}')
        raw = path.read_bytes()
        # This is the original record_environment.py API and encode semantics.
        row['metadata'][filename] = {
            'path': str(path), 'raw_sha256': sha(raw),
            'text_sha256': sha(content.encode('utf-8')),
            'match_mode': 'Distribution.read_text_utf8_universal_newlines_text_sha256',
        }
    for filename in ('RECORD', 'direct_url.json'):
        content = dist.read_text(filename)
        row[filename + '_text_sha256_informational'] = None if content is None else sha(content.encode('utf-8'))
    return row


def compare(expected, observed, expected_count):
    errors = []
    wanted = {}
    actual = {}
    for item in expected:
        key = canon(item['name'])
        if key in wanted:
            errors.append('Duplicate canonical package in provenance: ' + key)
        wanted[key] = item
    for item in observed:
        key = canon(item['name'])
        if key in actual:
            errors.append('Duplicate canonical installed package: ' + key)
        actual[key] = item
    if len(expected) != expected_count:
        errors.append(f'Provenance distribution count {len(expected)} != {expected_count}')
    if len(observed) != expected_count:
        errors.append(f'Observed distribution count {len(observed)} != {expected_count}')
    missing = sorted(set(wanted) - set(actual))
    extra = sorted(set(actual) - set(wanted))
    if missing:
        errors.append('Missing packages: ' + ', '.join(missing))
    if extra:
        errors.append('Unexpected packages: ' + ', '.join(extra))
    for name in sorted(set(wanted) & set(actual)):
        target, item = wanted[name], actual[name]
        if target['version'] != item['version']:
            errors.append(f'Version mismatch {name}: {item["version"]} != {target["version"]}')
        for filename in ('WHEEL', 'METADATA'):
            expected_sha = target.get(filename + '_sha256')
            check = item['metadata'][filename]
            check['expected_text_sha256'] = expected_sha
            check['match'] = bool(isinstance(expected_sha, str)
                                  and re.fullmatch('[0-9a-f]{64}', expected_sha)
                                  and check['text_sha256'] == expected_sha)
            if not check['match']:
                errors.append(f'{filename} text hash mismatch: {name}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provenance', type=Path, required=True)
    parser.add_argument('--provenance-sha256', required=True)
    parser.add_argument('--expected-prefix', type=Path, required=True)
    parser.add_argument('--expected-count', type=int, default=199)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists; use a new immutable report path')
    report = {'schema_version': 1, 'passed': False, 'errors': [], 'distributions': [],
              'recorded_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'script_sha256': sha(Path(__file__).read_bytes()),
              'python': sys.version, 'executable': sys.executable,
              'executable_resolved': str(Path(sys.executable).resolve()),
              'sys_prefix': sys.prefix, 'sys_base_prefix': sys.base_prefix,
              'expected_prefix': str(args.expected_prefix),
              'expected_count': args.expected_count,
              'qualification_scope': 'Package names/versions, WHEEL/METADATA text hashes and metadata locations only; no imports, compiled code integrity, GPU, serving or speed test',
              'excluded_from_equality': {'RECORD': 'Installer rewrites entry points, pyc and direct URL records',
                                         'direct_url.json': 'Original network wheel URL can differ from offline local-wheel installation'},
              'environment': {key: os.environ.get(key) for key in ('UV_OFFLINE', 'UV_PYTHON_DOWNLOADS', 'UV_CACHE_DIR', 'PYTHONNOUSERSITE')},
              'sys_path': sys.path}
    try:
        if not args.expected_prefix.is_absolute():
            raise ValueError('Expected prefix must be absolute')
        prefix = args.expected_prefix.resolve(strict=True)
        if Path(sys.prefix).resolve() != prefix or Path(sys.prefix).resolve() == Path(sys.base_prefix).resolve():
            raise ValueError('Run with the designated NEW virtualenv interpreter, not the base or another environment')
        raw = args.provenance.read_bytes()
        report['provenance_sha256'] = sha(raw)
        if report['provenance_sha256'] != args.provenance_sha256:
            raise ValueError('Original provenance SHA256 differs from required value')
        original = json.loads(raw)
        report['original_python'] = original['python']
        # Same pinned micro-version; compiler/build details are recorded separately.
        if sys.version.split()[0] != original['python'].split()[0]:
            report['errors'].append('Python version differs from original provenance')
        for dist in importlib.metadata.distributions():
            try:
                report['distributions'].append(inspect_distribution(dist, prefix))
            except Exception as exc:
                report['errors'].append(type(exc).__name__ + ': ' + str(exc))
        report['distributions'].sort(key=lambda row: row['name'])
        report['errors'].extend(compare(original['distributions'], report['distributions'], args.expected_count))
        report['observed_count'] = len(report['distributions'])
    except Exception as exc:
        report['errors'].append(type(exc).__name__ + ': ' + str(exc))
    report['passed'] = not report['errors']
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'passed': report['passed'], 'observed_count': report.get('observed_count'),
                      'error_count': len(report['errors']), 'output': str(args.output)}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
