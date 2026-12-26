"""Print a blind routing deck, or score recorded choices without running a model."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def load_cases():
    cases = {}
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        name = skill.parent.name
        path = skill.parent / "evals/queries.json"
        examples = json.loads(path.read_bytes(), object_pairs_hook=unique_fields)
        if not isinstance(examples, list) or not examples:
            raise ValueError(f"{name}: expected routing examples")
        for example in examples:
            if not isinstance(example, dict) or not isinstance(example.get("should_trigger"), bool):
                raise ValueError(f"{name}: expected boolean should_trigger")
            query = example.get("query")
            if not isinstance(query, str) or not query.strip():
                raise ValueError(f"{name}: expected a nonblank query")
            key = hashlib.sha256(f"{name}\n{query}".encode()).hexdigest()[:16]
            if key in cases:
                raise ValueError(f"duplicate case ID: {key}")
            cases[key] = (name, query, example["should_trigger"])
    if not cases:
        raise ValueError("no routing cases found")
    return cases


def score(cases, answers):
    if not isinstance(answers, list) or not answers:
        raise ValueError("expected a nonempty list of routing decisions")
    names = {skill for skill, _, _ in cases.values()}
    targets = {"correct": 0, "total": 0}
    near_misses = {"avoided": 0, "total": 0}
    seen = set()
    errors = []
    for answer in answers:
        if not isinstance(answer, dict) or set(answer) != {"id", "query", "choice"}:
            raise ValueError("every decision needs id, query and choice")
        key, choice = answer["id"], answer["choice"]
        if not isinstance(key, str) or key not in cases or key in seen:
            raise ValueError("unknown or repeated ID")
        seen.add(key)
        name, query, positive = cases[key]
        if query != answer["query"]:
            raise ValueError(f"{key}: query changed")
        if choice is not None and (not isinstance(choice, str) or choice not in names):
            raise ValueError(f"{key}: expected a catalog name or null")
        matched = choice == name
        if positive:
            targets["total"] += 1
            targets["correct"] += matched
        else:
            near_misses["total"] += 1
            near_misses["avoided"] += not matched
        if matched != positive:
            errors.append({"id": key, "skill": name, "should_trigger": positive, "choice": choice})
    return {"targets": targets, "near_misses": near_misses,
            "unscored": len(cases) - len(seen), "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("decisions", type=Path, nargs="?", help="completed deck or subset, in JSON")
    args = parser.parse_args()
    try:
        cases = load_cases()
        if args.decisions is None:
            report = [{"id": key, "query": cases[key][1], "choice": ""} for key in sorted(cases)]
        else:
            decisions = json.loads(args.decisions.read_bytes(), object_pairs_hook=unique_fields)
            report = score(cases, decisions)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
