"""Prepare blind tasks and score recorded choices or human marks, without running a model."""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

# In isolated mode Python omits even the directory of this repository tool.
if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate_skills import ROOT, check_examples, check_queries, frontmatter, read_eval


def identifier(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Case:
    name: str
    query: str
    positive: bool
    alternatives: tuple[str, ...]
    expected: str | None
    run: int


def load_cases(skills, split, runs):
    cases = {}
    seen_queries = {}
    for name, folder in skills.items():
        groups = defaultdict(dict)
        for example in check_queries(folder / 'evals/queries.json', seen_queries):
            query = example['query']
            positive = example['should_trigger']
            alternatives = example.get('alternatives', [])
            expected = example.get('expected')
            key = identifier(f'{name}\n{query}')
            groups[positive][key] = (name, query, positive, tuple(alternatives), expected)
        # Stable for a fixed revision. Split positives and negatives independently.
        for group in groups.values():
            cut = round(len(group) * 0.6)
            for index, key in enumerate(sorted(group)):
                if split != 'all' and (index < cut) != (split == 'train'):
                    continue
                for run in range(1, runs + 1):
                    uid = key if runs == 1 else identifier(f'{key}\n{run}')
                    if uid in cases:
                        raise ValueError('duplicate case ID')
                    cases[uid] = Case(*group[key], run)
    if not cases:
        raise ValueError('no routing cases found')
    return cases


def counts():
    return {'correct': 0, 'total': 0}


def record(tally, correct):
    tally['total'] += 1
    tally['correct'] += int(correct)


def routing_counts() -> dict[str, dict[str, int]]:
    return {'targets': counts(), 'accepted': counts(), 'near_misses': {'avoided': 0, 'total': 0},
            'clarifications': counts(), 'abstentions': counts()}


def score(cases, answers, names, runs):
    if not isinstance(answers, list) or not answers:
        raise ValueError('expected a nonempty list of routing decisions')
    trials = [{'run': i + 1, **routing_counts(), 'unscored': 0} for i in range(runs)]
    seen = set()
    errors = []
    keys = {'id', 'query', 'choice'} | ({'run'} if runs > 1 else set())
    for answer in answers:
        if not isinstance(answer, dict) or answer.keys() != keys:
            raise ValueError('keep the original deck fields')
        key, choice = answer['id'], answer['choice']
        if not isinstance(key, str) or key not in cases or key in seen:
            raise ValueError('unknown or repeated ID')
        seen.add(key)
        case = cases[key]
        if (case.query != answer['query'] or type(answer.get('run', 1)) is not int
                or case.run != answer.get('run', 1)):
            raise ValueError(f'{key}: query or run changed')
        if choice is not None and (not isinstance(choice, str) or (choice not in names and choice != 'clarify')):
            raise ValueError(f'{key}: expected a catalog name, clarify or null')
        trial = trials[case.run - 1]
        matched = choice == case.name
        if case.positive:
            correct = matched or choice in case.alternatives
            record(trial['targets'], matched)
            record(trial['accepted'], correct)
        else:
            trial['near_misses']['total'] += 1
            trial['near_misses']['avoided'] += not matched
            correct = not matched
            if case.expected == 'clarify':
                correct = choice == 'clarify'
                record(trial['clarifications'], correct)
            elif case.expected == 'abstain':
                correct = choice is None
                record(trial['abstentions'], correct)
        if not correct:
            error = {'id': key, 'skill': case.name, 'should_trigger': case.positive,
                     'choice': choice, 'expected': case.expected}
            if runs > 1:
                error['run'] = case.run
            errors.append(error)
    for key, case in cases.items():
        if key not in seen:
            trials[case.run - 1]['unscored'] += 1
    totals = routing_counts()
    for metric, tally in totals.items():
        for field in tally:
            tally[field] = sum(trial[metric][field] for trial in trials)
    return {**totals, 'runs': trials, 'unscored': len(cases) - len(seen), 'errors': errors}


def tasks(skills):
    result = {}
    for name, folder in skills.items():
        for file, item in check_examples(folder).items():
            key = identifier(f'{name}\n{file}\n' + json.dumps(item, sort_keys=True))
            result[key] = {'id': key, **{k: item[k] for k in ('request', 'inputs', 'expected', 'limits')}}
    return result


def review(rubrics, answers):
    if not isinstance(answers, list) or not answers:
        raise ValueError('expected a nonempty list of marked tasks')
    seen = set()
    totals = {'expected': counts(), 'limits': counts()}
    passed = 0
    for row in answers:
        if not isinstance(row, dict) or row.keys() != {'id', 'expected', 'limits'}:
            raise ValueError('each review needs id, expected and limits')
        key = row['id']
        if not isinstance(key, str) or key not in rubrics or key in seen:
            raise ValueError('unknown or repeated task ID')
        seen.add(key)
        for section, tally in totals.items():
            marks = row[section]
            if (not isinstance(marks, list) or not marks or len(marks) != len(rubrics[key][section])
                    or not all(type(v) is bool for v in marks)):
                raise ValueError(f'{key}: one boolean per {section} criterion required')
            for value in marks:
                record(tally, value)
        passed += all(row['expected']) and all(row['limits'])
    return {'passed': passed, 'reviewed': len(seen), 'unscored': len(rubrics) - len(seen), **totals}


def report(args):
    skills = {p.parent.name: p.parent for p in sorted((ROOT / 'skills').glob('*/SKILL.md'))}
    if args.catalog == 'names':
        return list(skills)
    if args.catalog == 'descriptions':
        result = []
        for name, folder in skills.items():
            meta = frontmatter((folder / 'SKILL.md').read_text(encoding='utf-8'))
            if not meta or meta.get('name') != name or not isinstance(meta.get('description'), str):
                raise ValueError(f'{name}: invalid skill metadata')
            result.append({'name': name, 'description': meta['description']})
        return result
    if args.tasks or args.rubric or args.review:
        items = tasks(skills)
        if args.review:
            return review(items, read_eval(args.review))
        if args.rubric:
            return [items[key] for key in sorted(items)]
        return [{k: items[key][k] for k in ('id', 'request', 'inputs')} for key in sorted(items)]
    cases = load_cases(skills, args.split, args.runs)
    if args.decisions:
        return score(cases, read_eval(args.decisions), skills, args.runs)
    return [{'id': key, 'query': cases[key].query, 'choice': '',
             **({'run': cases[key].run} if args.runs > 1 else {})} for key in sorted(cases)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('decisions', type=Path, nargs='?', help='completed deck or subset, in JSON')
    parser.add_argument('--split', choices=['train', 'validation', 'all'], default='all')
    parser.add_argument('--runs', type=int, default=1, metavar='N', help='repeat the deck 1 to 20 times')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--catalog', choices=['names', 'descriptions'])
    modes.add_argument('--tasks', action='store_true', help='print blind answer tasks')
    modes.add_argument('--rubric', action='store_true', help='print private answer keys')
    modes.add_argument('--review', type=Path, help='score human marks against the answer keys')
    args = parser.parse_args()
    if not 1 <= args.runs <= 20:
        parser.error('runs must be between 1 and 20')
    if (args.catalog or args.tasks or args.rubric or args.review) and (
            args.decisions or args.runs != 1 or args.split != 'all'):
        parser.error('decisions, --split and --runs are for routing only')
    try:
        output = report(args)
    except (ImportError, OSError, KeyError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
