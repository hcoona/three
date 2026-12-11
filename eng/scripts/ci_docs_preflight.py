"""Resolve exact CI endpoints and admit protected-main docs classifications."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

WORKFLOW = ".github/workflows/ci.yml"
RECEIPT = "receipt.json"
ARTIFACT = "ci-docs-classification"
MAX_RECEIPT_BYTES = 256 * 1024
MAX_CANDIDATE_BYTES = 90 * 1024
COMMIT = re.compile(r"(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64})")
REGULAR_MODE = "100644"


def git(*arguments: str, input_bytes: bytes | None = None) -> bytes:
    """Run a read-only Git operation on the current checkout."""
    return subprocess.check_output(
        ["git", "--no-replace-objects", *arguments], input=input_bytes
    )


def commit(value: object) -> str:
    """Require a full, nonzero Git commit identity."""
    if (
        not isinstance(value, str)
        or not COMMIT.fullmatch(value)
        or not value.strip("0")
    ):
        message = "CI endpoint requires a full nonzero commit identity."
        raise ValueError(message)
    return value.lower()


def resolve(event: str, payload: dict, tested: str) -> tuple[str, str, bool]:
    """Resolve the same tested comparison as GitHubComparison."""
    candidate = commit(tested)
    if not isinstance(payload, dict):
        message = "The native event payload must be an object."
        raise TypeError(message)
    if event == "workflow_dispatch":
        return candidate, candidate, True
    if event == "pull_request":
        return commit(payload["pull_request"]["base"]["sha"]), candidate, False
    if event == "merge_group" and payload.get("action") == "checks_requested":
        basis, endpoint = (
            payload["merge_group"]["base_sha"],
            payload["merge_group"]["head_sha"],
        )
    elif event == "push" and payload.get("deleted") is False:
        basis, endpoint = payload["before"], payload["after"]
    else:
        message = f"Unsupported or malformed CI event: {event}."
        raise ValueError(message)
    if commit(endpoint) != candidate:
        message = "Native event target differs from the tested candidate."
        raise ValueError(message)
    return commit(basis), candidate, False


def require_commit(revision: str) -> None:
    """Require the named object to be a commit and its root tree to resolve."""
    if git("cat-file", "-t", revision).strip() != b"commit":
        message = f"CI endpoint {revision} must name a commit."
        raise ValueError(message)
    git("cat-file", "-t", f"{revision}^{{tree}}")


def tree_identity(revision: str, paths: dict[str, str]) -> str | None:
    """Keep every name, mode and unadmitted object ID in a Git tree digest."""
    digest = hashlib.sha256()
    selected = {path.encode(): mode.encode() for path, mode in paths.items()}
    selected_objects: list[bytes] = []
    for entry in git("ls-tree", "-rtz", "--full-tree", revision).split(b"\0")[
        :-1
    ]:
        header, path = entry.split(b"\t", 1)
        mode, kind, oid = header.split(b" ")
        if path in selected:
            if mode != selected.pop(path) or kind != b"blob":
                return None
            selected_objects.append(oid)
            header = mode + b" blob -"
        elif kind == b"tree":
            # The entries below each directory encode its normalized identity.
            header = mode + b" tree -"
        digest.update(header + b"\t" + path + b"\0")
    if selected or not selected_objects:
        return None
    kinds = git(
        "cat-file",
        "--batch-check=%(objecttype)",
        input_bytes=b"\n".join(selected_objects) + b"\n",
    ).splitlines()
    return (
        digest.hexdigest()
        if kinds == [b"blob"] * len(selected_objects)
        else None
    )


def changed_records(basis: str, candidate: str) -> list[str]:
    """Return paths for regular Markdown edits or an empty list."""
    raw = git(
        "diff",
        "--raw",
        "--no-renames",
        "--no-abbrev",
        "-z",
        basis,
        candidate,
        "--",
    )
    fields = raw.split(b"\0")[:-1]
    if len(fields) % 2:
        message = "Malformed raw Git comparison."
        raise ValueError(message)
    changes = []
    for header, path in zip(fields[::2], fields[1::2], strict=True):
        old_mode, new_mode, old_blob, new_blob, status = header.split()
        if (
            status != b"M"
            or old_mode != b":100644"
            or new_mode != b"100644"
            or old_blob == new_blob
        ):
            return []
        try:
            changes.append(path.decode())
        except UnicodeDecodeError:
            return []
    return changes if all(path.endswith(".md") for path in changes) else []


def same_tree(
    receipt: dict, origin: str, basis: str, candidate: str, changes: list[str]
) -> bool:
    """Match the receipt's path modes and tree at all endpoints."""
    paths = receipt["paths"]
    if (
        not isinstance(paths, dict)
        or not paths
        or any(
            not isinstance(path, str)
            or not path.endswith(".md")
            or mode != REGULAR_MODE
            for path, mode in paths.items()
        )
        or not set(changes) <= paths.keys()
    ):
        return False
    return all(
        (identity := tree_identity(revision, paths)) is not None
        and identity == receipt["tree"]
        for revision in dict.fromkeys((origin, basis, candidate))
    )


class Api:
    """Read the Actions authority with no credential on artifact redirects."""

    def __init__(self, url: str, token: str, repository: str) -> None:
        """Use the repository API at the GitHub HTTPS authority."""
        if urllib.parse.urlsplit(url).scheme != "https":
            message = "HTTPS is required for the Actions API."
            raise ValueError(message)
        self.url = f"{url}/repos/{repository}"
        self.token = token

    def request(self, path: str, limit: int) -> bytes:
        """Read bounded API or redirected archive content."""
        request = urllib.request.Request(  # noqa: S310
            self.url + path,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        request.add_unredirected_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            data = response.read(limit + 1)
        if len(data) > limit:
            message = "Actions evidence exceeded its size limit."
            raise ValueError(message)
        return data

    def json(self, path: str) -> dict:
        """Read Actions metadata."""
        return json.loads(self.request(path, 512 * 1024))

    def receipt(self, artifact: dict) -> dict:
        """Read the exact archived receipt and validate the service digest."""
        archive = self.request(
            f"/actions/artifacts/{int(artifact['id'])}/zip", MAX_RECEIPT_BYTES
        )
        if (
            artifact["digest"]
            != "sha256:" + hashlib.sha256(archive).hexdigest()
        ):
            message = "The downloaded classification archive digest differs."
            raise ValueError(message)
        with zipfile.ZipFile(io.BytesIO(archive)) as package:
            if (
                package.namelist() != [RECEIPT]
                or package.getinfo(RECEIPT).file_size > MAX_RECEIPT_BYTES
            ):
                message = "The classification archive has unexpected content."
                raise ValueError(message)
            return json.loads(package.read(RECEIPT))


def protected_run(run: dict, repository: str) -> bool:
    """Accept a completed protected-main push on the designated workflow."""
    return (
        run["path"] == WORKFLOW
        and run["event"] == "push"
        and run["head_branch"] == "main"
        and run["status"] == "completed"
        and run["conclusion"] == "success"
        and run["repository"]["full_name"] == repository
        and run["head_repository"]["full_name"] == repository
        and type(run["id"]) is int
        and type(run["run_attempt"]) is int
    )


def bound_artifact(artifact: dict, name: str, run: dict) -> bool:
    """Match the named immutable artifact to its authoritative producer."""
    producer = artifact["workflow_run"]
    return (
        artifact["name"] == name
        and artifact["expired"] is False
        and type(artifact["id"]) is int
        and artifact["id"] > 0
        and producer["id"] == run["id"]
        and producer["head_branch"] == run["head_branch"]
        and producer["head_sha"] == run["head_sha"]
        and producer["repository_id"] == run["repository"]["id"]
        and producer["head_repository_id"] == run["head_repository"]["id"]
    )


def classification(
    api: Api,
    repository: str,
    basis: str,
    candidate: str,
    changes: list[str],
) -> dict | None:
    """Find a recent ancestor classification from the authoritative workflow."""
    runs = api.json(
        "/actions/workflows/ci.yml/runs?branch=main&event=push&status=success&per_page=5"
    )
    for run in runs["workflow_runs"]:
        if not protected_run(run, repository):
            continue
        origin = commit(run["head_sha"])
        if subprocess.run(
            [
                "git",
                "--no-replace-objects",
                "merge-base",
                "--is-ancestor",
                origin,
                basis,
            ],
            check=False,
            capture_output=True,
        ).returncode:
            continue
        run_id, attempt = run["id"], run["run_attempt"]
        name = f"{ARTIFACT}-{attempt}"
        artifacts = api.json(f"/actions/runs/{run_id}/artifacts?name={name}")[
            "artifacts"
        ]
        matching = [
            item for item in artifacts if bound_artifact(item, name, run)
        ]
        if len(matching) != 1:
            continue
        artifact = matching[0]
        receipt = api.receipt(artifact)
        if (
            receipt["format"] == 1
            and receipt["repository"] == repository
            and receipt["commit"] == origin
            and receipt["workflow"] == WORKFLOW
            and receipt["runId"] == run_id
            and receipt["runAttempt"] == attempt
            and same_tree(receipt, origin, basis, candidate, changes)
        ):
            return {
                "commit": origin,
                "runId": run_id,
                "runAttempt": attempt,
                "artifactId": artifact["id"],
            }
    return None


def select(
    basis: str,
    candidate: str,
    *,
    full: bool,
    lookup: Callable[[str, str, list[str]], dict | None],
) -> dict:
    """Distinguish ordinary planning from current, proven documentation work."""
    require_commit(basis)
    require_commit(candidate)
    if (
        commit(git("rev-parse", "--verify", "HEAD").decode().strip())
        != candidate
    ):
        message = "The checkout must be at the tested candidate commit."
        raise ValueError(message)
    result: dict[str, object] = {
        "base": basis,
        "candidate": candidate,
        "full": full,
        "route": "ordinary",
    }
    if full or not (changes := changed_records(basis, candidate)):
        return result
    try:
        source = lookup(basis, candidate, changes)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        zipfile.BadZipFile,
        subprocess.CalledProcessError,
    ) as error:
        print(
            "Optional documentation classification unavailable "
            f"({type(error).__name__}).",
            file=sys.stderr,
        )
        return result
    if source is not None:
        result.update(route="docs", changedFiles=changes, classification=source)
    return result


def write_json(output: Path, document: dict) -> None:
    """Write one current scope or classification document."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def export_candidates(scope: Path) -> None:
    """Project the optional native candidate array into a workflow output."""
    value = json.loads(scope.read_text(encoding="utf-8")).get(
        "documentation_candidates"
    )
    payload = json.dumps(value, ensure_ascii=True, separators=(",", ":"))
    if candidate_paths(payload):
        append_output("documentation_candidates", payload)


def append_output(name: str, value: str) -> None:
    """Set a single record in the Actions output protocol."""
    with Path(os.environ["GITHUB_OUTPUT"]).open(
        "a", encoding="utf-8"
    ) as outputs:
        print(f"{name}={value}", file=outputs)


def candidate_paths(encoded: str) -> set[str]:
    """Read a bounded optional native candidate array."""
    if not encoded or len(encoded.encode()) > MAX_CANDIDATE_BYTES:
        return set()
    paths = json.loads(encoded)
    if not isinstance(paths, list) or not all(
        isinstance(path, str) and path.endswith(".md") for path in paths
    ):
        return set()
    return set(paths)


def emit(output: Path) -> None:
    """Emit a reusable classification on the successful ordinary push join."""
    if (
        os.environ["GITHUB_EVENT_NAME"] != "push"
        or os.environ["GITHUB_REF"] != "refs/heads/main"
    ):
        message = "Classification may be emitted only for a main push."
        raise ValueError(message)
    names = candidate_paths(os.environ.get("DOCS_SCOPE_CANDIDATES", ""))
    names &= candidate_paths(os.environ.get("DOCS_PYTHON_PATHS", ""))
    names &= candidate_paths(os.environ.get("DOCS_RUBY_PATHS", ""))
    if not names:
        return
    paths = dict.fromkeys(sorted(names), REGULAR_MODE)
    origin = commit(os.environ["GITHUB_SHA"])
    require_commit(origin)
    identity = tree_identity(origin, paths)
    if identity is None:
        message = (
            "The classified paths are absent or have unsupported Git modes."
        )
        raise ValueError(message)
    write_json(
        output,
        {
            "format": 1,
            "repository": os.environ["GITHUB_REPOSITORY"],
            "commit": origin,
            "workflow": WORKFLOW,
            "runId": int(os.environ["GITHUB_RUN_ID"]),
            "runAttempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
            "tree": identity,
            "paths": paths,
        },
    )


def main() -> int:
    """Expose the ordinary producer and the lightweight preflight to Actions."""
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    producer = modes.add_parser("emit")
    producer.add_argument("output", type=Path)
    projection = modes.add_parser("candidates")
    projection.add_argument("scope", type=Path)
    reader = modes.add_parser("select")
    reader.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.mode == "emit":
        try:
            emit(args.output)
        except (
            OSError,
            TypeError,
            ValueError,
            subprocess.CalledProcessError,
        ) as error:
            print(
                "Optional documentation classification omitted "
                f"({type(error).__name__}).",
                file=sys.stderr,
            )
        else:
            if args.output.is_file():
                append_output("available", "true")
        return 0
    if args.mode == "candidates":
        export_candidates(args.scope)
        return 0
    event = os.environ["GITHUB_EVENT_NAME"]
    payload = json.loads(
        Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8")
    )
    base, candidate, full = resolve(event, payload, os.environ["GITHUB_SHA"])
    repository = os.environ["GITHUB_REPOSITORY"]
    api = Api(
        os.environ["GITHUB_API_URL"], os.environ.get("GH_TOKEN", ""), repository
    )
    result = select(
        base,
        candidate,
        full=full,
        lookup=lambda base, candidate, changes: classification(
            api, repository, base, candidate, changes
        ),
    )
    if result["route"] == "docs":
        write_json(args.output, result)
    for name in ("route", "base", "candidate"):
        append_output(name, result[name])
    return 0


if __name__ == "__main__":
    sys.exit(main())
