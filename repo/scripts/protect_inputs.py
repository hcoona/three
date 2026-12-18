"""Best-effort checks for writes exposed by local agent tools (INPUT-001)."""

import json
import os
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

PATCH_PATH = re.compile(
    r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", re.MULTILINE
)
EDITORS = {"edit", "create", "str_replace_editor", "edit_file", "write_file"}
SHELLS = {"Bash", "bash", "run_command"}
READ_ONLY = (
    "Original inputs are read-only for agents. Propose edits in a derived document. "
    "For an intact relocation use git mv and follow INPUT-005."
)


def protected(root: Path, path: Path) -> bool:
    # Keep the spelled path too, in case a link points out of the collection.
    for candidate in (
        Path(os.path.abspath(path)),
        Path(os.path.realpath(path, strict=os.path.ALLOW_MISSING)),
    ):
        if candidate.is_relative_to(root):
            parts = candidate.relative_to(root).parts
            if any(
                a.casefold() == "docs" and b.casefold() == "00-human-input"
                for a, b in zip(parts, parts[1:], strict=False)
            ):
                return True
    return False


def originals_below(root: Path, path: Path) -> Iterator[Path]:
    # Only inspect trees on removal or relocation, including untracked inputs.
    if path.is_dir() and not path.is_symlink() and path.resolve().is_relative_to(root):
        for folder in path.rglob("00-human-input", case_sensitive=False):
            if folder.parent.name.casefold() == "docs":
                yield folder


def unsafe_rename(root: Path, source: Path, target: Path) -> bool:
    if target.is_dir():
        target /= source.name
    source_protected = protected(root, source)
    target_protected = protected(root, target)
    if source_protected or target_protected:
        return source_protected != target_protected or os.path.lexists(target)
    return any(
        os.path.lexists(target)
        or not protected(root, target / folder.relative_to(source))
        for folder in originals_below(root, source)
    )


def copy_destination(args: list[str | None]) -> str | None:
    options = iter(args)
    for arg in options:
        if arg is None:
            continue
        if arg == "--":
            break
        if arg == "--target-directory":
            return next(options, None)
        if arg.startswith("--target-directory="):
            return required(arg.partition("=")[2])
        # Short flags without values can precede -t, as in cp -at or install -Dt.
        if target := re.fullmatch(r"-[abCcDdFfHiLlNnPpRrsTuvx]*t(.*)", arg):
            return target[1] or next(options, None)
    return args[-1] if args else None


def sed_targets(args: list[str | None]) -> list[str | None]:
    """An expression or a script file can replace the first positional script."""
    options = iter(args)
    positional = []
    explicit_script = False
    for arg in options:
        if arg == "--":
            positional.extend(options)
            break
        if arg is None:
            positional.append(None)
        elif arg in {"-e", "--expression", "-f", "--file"}:
            next(options, None)
            explicit_script = True
        elif arg.startswith(("-e", "-f", "--expression=", "--file=")):
            explicit_script = True
        elif not arg.startswith("-"):
            positional.append(arg)
    return positional if explicit_script else positional[1:]


def writes_input(root: Path, cwd: Path, words: list[str | None]) -> bool:
    if not words:
        return False
    git_move = words[:2] == ["git", "mv"]
    if git_move or words[:2] == ["git", "rm"]:
        words = words[1:]
    tool = Path(words[0] or "").name
    args = words[1:]
    if tool in {"cp", "install"}:
        target = copy_destination(args)
        return target is not None and protected(root, cwd / target)
    if tool == "sed" and any(w and w.startswith(("-i", "--in-place")) for w in args):
        return any(protected(root, cwd / path) for path in sed_targets(args) if path)
    paths = [cwd / w for w in args if w and not w.startswith("-")]
    if git_move and len(paths) == 2:
        return unsafe_rename(root, *paths)
    if tool in {"rm", "mv"}:
        return any(
            protected(root, path) or any(originals_below(root, path)) for path in paths
        )
    if tool not in {"tee", "unlink", "touch", "rmdir"}:
        return False
    return any(protected(root, path) for path in paths)


def literal(word: dict[str, Any]) -> str | None:
    """Read one shfmt word. Keep an unknown argument in its original position."""
    chunks = []
    for part in word.get("Parts", []):
        if part.get("Dollar"):
            return None
        match part["Type"]:
            case "Lit":
                # shfmt retains backslashes in literal fragments.
                escapes = (
                    r'\\([$`"\\])' if word.get("Type") == "DblQuoted" else r"\\(.)"
                )
                chunks.append(re.sub(escapes, r"\1", part.get("Value", "")))
            case "SglQuoted":
                # shfmt omits Value for an empty quoted argument.
                chunks.append(part.get("Value", ""))
            case "DblQuoted":
                value = literal(part)
                if value is None:
                    return None
                chunks.append(value)
            case _:
                return None
    return "".join(chunks)


def shell_violation(root: Path, cwd: Path, command: str) -> bool:
    """Parse command text as data. Never run the command or evaluate expansions."""
    parsed = subprocess.run(
        ["shfmt", "--language-dialect", "bash", "--to-json"],
        input=command.encode(),
        capture_output=True,
        timeout=2,
        check=True,
    )
    tree = json.loads(parsed.stdout)
    if tree.get("Type") != "File":
        raise ValueError("Expected a shfmt syntax tree")
    return checked_directory(root, cwd, tree) is None


def command_words(args: list[dict[str, Any]]) -> list[str | None]:
    words = [literal(arg) for arg in args]
    if words and Path(words[0] or "").name == "sed":
        # In sed -i"$suffix" only the backup suffix is dynamic.
        for index, arg in enumerate(args[1:], 1):
            if words[index] is not None:
                continue
            first = arg["Parts"][0]
            if first["Type"] == "DblQuoted" and first.get("Parts"):
                first = first["Parts"][0]
            if first["Type"] == "Lit" and first.get("Value", "").startswith(
                ("-i", "--in-place=")
            ):
                words[index] = "-i"
    return words


def checked_directory(root: Path, cwd: Path, node: Any) -> Path | None:
    """Return the directory after literal cd, or None for a blocked write."""
    if isinstance(node, list):
        for child in node:
            location = checked_directory(root, cwd, child)
            if location is None:
                return None
            cwd = location
        return cwd
    if not isinstance(node, dict):
        return cwd

    for redirect in node.get("Redirs", []):
        if redirect["Op"] in {">", ">>", ">|", ">&", "&>", "&>>", "<>"}:
            target = literal(redirect["Word"])
            if target and protected(root, cwd / target):
                return None

    match node.get("Type"):
        case "File" | "Block":
            return checked_directory(root, cwd, node.get("Stmts", []))
        case "BinaryCmd" if node["Op"] in {"&&", "||"}:
            left = checked_directory(root, cwd, node["X"])
            if left is None:
                return None
            if node["Op"] == "&&":
                return checked_directory(root, left, node["Y"])
            # In 'cd dir || exit', inspect the fallback from the original
            # directory and follow the successful cd for the next statement.
            return left if checked_directory(root, cwd, node["Y"]) else None
        case "CallExpr":
            words = command_words(node.get("Args", []))
            if writes_input(root, cwd, words):
                return None
            if len(words) == 2 and words[0] == "cd" and words[1]:
                return cwd / words[1]

    # Inspect nested statements without propagating directory changes out
    # of pipelines, subshells, substitutions or conditional branches.
    result = cwd
    for key, child in node.items():
        location = checked_directory(root, cwd, child)
        if location is None:
            return None
        if key == "Cmd" and not node.get("Background"):
            result = location
    return result


def required(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError("Missing tool argument")
    return value


def violation(root: Path, cwd: Path, name: str, args: dict[str, Any]) -> bool:
    if name == "apply_patch":
        paths = PATCH_PATH.findall(
            required(args.get("command") or args.get("input") or args.get("patch"))
        )
        return not paths or any(protected(root, cwd / path.strip()) for path in paths)
    if name == "str_replace_editor" and args.get("command") == "view":
        return False
    if name in EDITORS:
        return protected(root, cwd / required(args.get("path") or args.get("Path")))
    command = required(args.get("command") or args.get("CommandLine"))
    return shell_violation(root, cwd, command)


def check(root: Path, event: dict[str, Any]) -> dict[str, Any] | None:
    """Return the host's denial format. Leave other permission checks in force."""
    if "toolCall" in event:
        name, args = event["toolCall"].get("name"), event["toolCall"].get("args")
    elif "toolName" in event:
        name, args = event["toolName"], event.get("toolArgs")
    else:
        name, args = event.get("tool_name"), event.get("tool_input")

    blocked = False
    reason = READ_ONLY
    if name == "apply_patch" or name in EDITORS or name in SHELLS:
        try:
            if isinstance(args, str):
                args = json.loads(args)
            cwd = Path(required(event.get("cwd")))
            if not cwd.is_absolute() or not isinstance(args, dict):
                raise ValueError("Missing tool arguments or working directory")
            blocked = violation(root, cwd, name, args)
        except FileNotFoundError:
            blocked = True
            reason = "Install the repository tools with mise install --locked."
        except OSError, ValueError, subprocess.SubprocessError, RecursionError:
            blocked = True
            reason = (
                "Cannot determine write targets. Use a direct tool with explicit paths."
            )

    if "toolCall" in event:
        return (
            {"decision": "deny", "reason": reason} if blocked else {"decision": "allow"}
        )
    if not blocked:
        return None
    denial = {"permissionDecision": "deny", "permissionDecisionReason": reason}
    if "toolName" in event:
        return denial
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", **denial}}
