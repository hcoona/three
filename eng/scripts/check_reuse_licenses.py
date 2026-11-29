# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Check the onboarded REUSE paths, including when shared metadata changes."""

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
    license_text = ROOT / "LICENSES/LGPL-3.0-or-later.txt"
    if (
        not license_text.is_file()
        or license_text.read_bytes() != (ROOT / "COPYING.LESSER").read_bytes()
    ):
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
        ["uvx", "--from", "reuse==6.3.0", "reuse", "lint-file", "--", *files],
        cwd=ROOT,
        check=False,
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
