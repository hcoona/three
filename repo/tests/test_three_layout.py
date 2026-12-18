"""LAYOUT-001: preserve local discovery after moving .NET build profiles."""

import shutil
import subprocess
from pathlib import Path

from repo.scripts import node

ROOT = Path(__file__).resolve().parents[2]


def test_dotnet_outputs_do_not_hide_other_scopes(git_worktree: Path) -> None:
    root = git_worktree
    for folder in (
        ".",
        "scopes/eng",
        "scopes/hexo-renderer-asciidoc",
        "scopes/CircularList",
    ):
        ignore = Path(folder) / ".gitignore"
        if (ROOT / ignore).is_file():
            (root / ignore).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / ignore, root / ignore)

    member = root / "scopes/hexo-renderer-asciidoc"
    project = member / "bin/package.json"
    spec = member / "tests/bin/example.test.ts"
    ordinary = member / "obj/helper.py"
    sources = (project, spec, ordinary)
    outputs = (
        root / "scopes/eng/src/obj/project.assets.json",
        root / "scopes/CircularList/src/bin/output.dll",
        root
        / "scopes/CircularList/tests/CircularList.UnitTest/TestResults/results.trx",
    )
    for path in (*sources, *outputs):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--others", "--exclude-standard"],
        cwd=root,
    )
    visible = {root / p for p in names.decode().split("\0") if p}
    assert set(sources) <= visible
    assert not set(outputs) & visible
    assert node.test_files(root) == {spec}
