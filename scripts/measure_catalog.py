"""Recompute the aggregate catalog checks. No model calls or user data."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_catalog as site


def measure():
    scripts = site.ROOT / 'scripts'
    catalog, messages = site.page_data(site.collect())
    payload = site.inline_json({'catalog': catalog, 'messages': messages}).encode('utf-8')
    search = subprocess.check_output(['node', scripts / 'benchmark_search.js'], input=payload, timeout=60)
    reports = subprocess.check_output([sys.executable, '-I', '-B', scripts / 'benchmark_analyzers.py'], timeout=60)
    return {'search': json.loads(search), 'reports': json.loads(reports)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare results with the public snapshot')
    args = parser.parse_args()
    result = measure()
    print(json.dumps(result, indent=2))
    if args.check and result != site.validator.read_eval(site.WEB / 'benchmarks.json'):
        sys.exit('Catalog measurements changed. Review and regenerate catalog/benchmarks.json.')
