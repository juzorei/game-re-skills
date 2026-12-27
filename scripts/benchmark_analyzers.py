"""Compare the offline analyzers with the standalone CLIs on shipped examples."""

import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'skills'

# Only the analyzer source is code. Send both inputs and CLI results as JSON
# on stdin. Compare across realms as serialized reports, not object prototypes.
CHECK = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const context = {};
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), context);
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
let passed = 0;
for (const {tool, inputs, expected} of cases) {
  const report = context.analyzeLocal(tool, inputs);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(report)), expected, `${tool} case ${passed + 1}`);
  passed++;
}
console.log(JSON.stringify({total: cases.length, passed}));
"""


def case(tool, inputs, script, *args):
    output = subprocess.check_output(
        [sys.executable, '-I', '-B', '-X', 'utf8', script, *args], timeout=10
    )
    return {
        'tool': tool,
        'inputs': {
            key: value.read_bytes().decode('utf-8') if isinstance(value, Path) else value
            for key, value in inputs.items()
        },
        'expected': json.loads(output),
    }


def examples():
    saves = SKILLS / 'savegame-diff'
    compare = saves / 'scripts' / 'savegame_diff.py'
    before, after, idle = (saves / 'assets' / f'{name}.json' for name in ('before', 'after', 'idle'))
    yield case('saves', dict(before=before, after=after, control=''), compare, before, after)
    yield case('saves', dict(before=before, after=after, control=idle), compare, before, after, '--control', idle)

    frames = SKILLS / 'frame-time-regression'
    baseline = frames / 'assets' / 'baseline.csv'
    candidate = frames / 'assets' / 'candidate.csv'
    yield case('frames', dict(baseline=baseline, candidate=candidate, budget='16'),
               frames / 'scripts' / 'frame_time_regression.py', baseline, candidate, '--budget-ms', '16')

    strings = SKILLS / 'localization-placeholders'
    for name in ('offers', 'hints'):
        pairs = strings / 'assets' / f'{name}.json'
        yield case('strings', dict(pairs=pairs), strings / 'scripts' / 'compare_format_slots.py', pairs)


def benchmark(cases):
    subprocess.run(
        ['node', '-e', CHECK, ROOT / 'catalog' / 'analyzers.js'],
        input=json.dumps(list(cases), allow_nan=False).encode('utf-8'), check=True, timeout=15,
    )


if __name__ == '__main__':
    benchmark(examples())
