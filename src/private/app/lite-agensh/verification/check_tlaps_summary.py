"""Reject missing, omitted or empty proofs in TLAPS 1.5.0 summaries."""

import argparse
import re
from collections import defaultdict
from pathlib import Path


def main() -> int:
    """Check the summaries for all explicitly requested proof modules."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("modules", nargs="+", type=Path)
    args = parser.parse_args()

    sections = re.split(
        r'^---- summary of module "([^"\n]+)" ----\n',
        args.summary.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    summaries = defaultdict(list)
    for name, section in zip(sections[1::2], sections[2::2], strict=True):
        body, end, _ = section.partition("\n====\n")
        summaries[name].append(body if end else None)

    incomplete = r"^  (?:missing|omitted)_proofs_count\b(?! = 0$)"
    for module in args.modules:
        matches = summaries.get(module.stem, [])
        if len(matches) != 1 or matches[0] is None:
            parser.error(f"{module} requires one complete TLAPS summary")
        body = matches[0]
        if re.search(incomplete, body, re.MULTILINE):
            parser.error(f"{module} contains missing or omitted proofs")
        obligations = re.findall(
            r"^  obligations_count = (\d+)$", body, re.MULTILINE
        )
        if len(obligations) != 1 or int(obligations[0]) == 0:
            parser.error(f"{module} has no valid positive obligation count")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
