# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception
#
# /// script
# requires-python = ">=3.12"
# dependencies = ["reuse==6.3.0"]
# ///

"""Check the onboarded REUSE paths, including when shared metadata changes."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCOPE = (
    ".github/workflows/release-triage.yml",
    "src/public/lib/nbgv-python/pyproject.toml",
    ":(glob)src/public/lib/nbgv-python/**/*.py",
    "src/public/lib/hexo-renderer-asciidoc/package.json",
    ":(glob)src/public/lib/hexo-renderer-asciidoc/src/**/*.ts",
    "src/public/lib/asciidoctor-latexmath/asciidoctor-latexmath.gemspec",
    ":(glob)src/public/lib/asciidoctor-latexmath/lib/**/*.rb",
)


def main() -> int:
    """Run REUSE over the selected files in the current checkout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("license_text", type=Path)
    parser.add_argument("canonical_text", type=Path)
    parser.add_argument("exception_text", type=Path)
    arguments = parser.parse_args()
    for path in vars(arguments).values():
        if not (ROOT / path).is_file():
            print(f"Missing REUSE input: {path}", file=sys.stderr)
            return 1
    if (ROOT / arguments.license_text).read_bytes() != (
        ROOT / arguments.canonical_text
    ).read_bytes():
        print(
            "The SPDX-named LGPL text must match COPYING.LESSER.",
            file=sys.stderr,
        )
        return 1

    tracked_and_new = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            *SCOPE,
        ],
        cwd=ROOT,
    )
    paths = dict.fromkeys(os.fsdecode(tracked_and_new).split("\0"))
    files = [path for path in paths if path and (ROOT / path).is_file()]
    if not files:
        print("No files matched the REUSE license scope.", file=sys.stderr)
        return 1
    return subprocess.run(
        [sys.executable, "-m", "reuse", "lint-file", "--", *files],
        cwd=ROOT,
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
