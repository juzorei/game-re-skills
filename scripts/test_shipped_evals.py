"""Keep the shipped evaluation set complete, without imposing it on test fixtures."""

import re

from validate_skills import ROOT, check_example, check_queries


def test_catalog_has_distinct_bilingual_decks_and_two_tasks_per_skill():
    seen = set()
    for document in sorted((ROOT / 'skills').glob('*/SKILL.md')):
        folder = document.parent / 'evals'
        cases = check_queries(folder / 'queries.json')
        assert len(cases) == 20, folder
        for positive, count in [(True, 12), (False, 8)]:
            group = [case['query'].strip().casefold() for case in cases if case['should_trigger'] == positive]
            assert len(group) == count, folder
            assert any(re.search('[а-яё]', q) for q in group), folder
            assert any(re.search('[a-z]', q) and not re.search('[а-яё]', q) for q in group), folder
            for query in group:
                assert query not in seen, (folder, query)
                seen.add(query)
        first, second = (check_example(folder / name) for name in ('example.json', 'second.json'))
        assert (first['request'], first['inputs']) != (second['request'], second['inputs']), folder
    assert seen
