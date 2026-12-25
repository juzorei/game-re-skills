"""Check references and uncertainty labels in a local evidence report."""

import argparse
import json
from pathlib import Path

OPEN = ("unknown", "ambiguous", "inferred")
STATES = OPEN + ("observed", "validated", "rejected")


def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def audit(doc: object) -> dict[str, object]:
    if not isinstance(doc, dict) or doc.get("schema_version") != "1.0" or not text(doc.get("skill")):
        raise ValueError("expected schema_version '1.0' and the producing skill name")
    sources, findings = doc.get("sources"), doc.get("findings")
    if not isinstance(sources, dict) or not all(text(k) and text(v) for k, v in sources.items()):
        raise ValueError("sources must map IDs to nonblank evidence descriptions")
    if not isinstance(findings, list) or not findings:
        raise ValueError("findings must be a nonempty list")
    ids = set()
    held_out = []
    unresolved = []
    for i, item in enumerate(findings):
        if not isinstance(item, dict) or not text(item.get("claim")):
            raise ValueError(f"findings[{i}] needs a claim")
        name, state = item.get("id"), item.get("status")
        if not text(name) or name in ids or state not in STATES:
            raise ValueError(f"findings[{i}] needs a unique id and a known status")
        ids.add(name)
        refs = item.get("evidence")
        if (not isinstance(refs, list) or not all(text(r) and r in sources for r in refs)
                or len(refs) != len(set(refs)) or (not refs and state != "unknown")):
            raise ValueError(f"{name}: cite distinct source IDs; only unknown may cite none")
        if state in OPEN:
            if not text(item.get("next_check")):
                raise ValueError(f"{name}: specify next_check")
            unresolved.append(name)
        if state in ("validated", "rejected"):
            check = item.get("check")
            if not text(check) or check not in sources or check in refs:
                raise ValueError(f"{name}: check must cite a separate source")
            held_out.append(name)
        elif "check" in item:
            raise ValueError(f"{name}: reserve check for validated or rejected claims")
    return {"skill": doc["skill"], "findings": len(ids),
            "with_holdout": held_out, "unresolved": unresolved}


def reject_constant(token: str) -> None:
    raise ValueError(f"invalid JSON constant: {token}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.report.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=unique, parse_constant=reject_constant)
        print(json.dumps(audit(data), indent=2))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
