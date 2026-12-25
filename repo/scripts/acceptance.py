"""Check the documentation routes for each scope of the typed catalog."""

import ast
import json
import os
import posixpath
import re
from collections.abc import Iterator
from itertools import chain
from pathlib import Path

SECTIONS = {
    "00-human-input",
    "01-governance",
    "02-architecture",
    "03-requirements",
    "04-contracts",
    "05-design",
    "06-acceptance",
    "07-operations",
}
IDENTIFIER = re.compile(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+")
ENTRY = re.compile(
    rf"- ([\w-]+): \[({IDENTIFIER.pattern})\]"
    r"\((06-acceptance/[\w.-]+\.md)#([\w-]+)\) — "
    r"(?:\[([^\]]+)\]\(([^)]+)\)|manual: (\S.*))"
)
BASIS = re.compile(r'\[[^\[\]]+\]\(([^()\s]+)(?:[ \t]+"[^"]*")?\)')
REFINES = re.compile(
    r"Refines \[([^]]+)\]\(([^)]+)\) via \[([^]]+)\]\(([^)]+)\): (\S.*)"
)
MODEL = re.compile(r"TLA\+: \[(\w+)\]\(([^)]+\.tla)\) → \[(\w+)\]\(([^)]+\.cfg)\)")
TEST_SUFFIXES = {
    ".py",
    ".rb",
    ".cs",
    ".ts",
    ".js",
    ".mjs",
    ".mts",
    ".cts",
    ".cjs",
    ".tsx",
    ".jsx",
}


def assets(owner: Path) -> Path:
    """Translate an already declared logical root, without discovering owners."""
    return Path("repo") if owner == Path() else owner


def scopes(catalog: dict) -> Iterator[tuple[Path, set[str]]]:
    yield Path(), {"repository"}
    for name, item in catalog["components"].items():
        yield Path(name), set(item["contracts"]) or {"component"}
    for name in catalog["jointContracts"]:
        yield Path(name), {"joint-contract"}
    for name, group in catalog["groups"].items():
        yield Path(name), {"group"}
        for child, item in group["components"].items():
            yield Path(name) / child, set(item["contracts"]) or {"component"}


def lines(file: Path) -> Iterator[str]:
    """Do not count example rows in fenced code blocks."""
    fence = ""
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.lstrip()
        if fence:
            if stripped.startswith(fence) and not stripped.strip(fence[0]):
                fence = ""
        elif block := re.match(r"~~~+|\x60{3,}", stripped):
            fence = block[0]
        else:
            yield line.rstrip()


def inventory(root: Path) -> tuple[list[tuple[Path, set[str]]], set[Path]]:
    """Use the same owner and checkout boundaries for both documentation checks."""
    import subprocess

    exported = subprocess.check_output(
        [
            "pkl",
            "eval",
            "--no-project",
            "--root-dir",
            ".",
            "--allowed-modules",
            "pkl:,file:",
            "--allowed-resources",
            "^$",
            "repo/verification/catalog/Export.pkl",
        ],
        cwd=root,
    )
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    )
    files = {Path(os.fsdecode(raw)) for raw in names.split(b"\0") if raw}
    try:
        return list(scopes(json.loads(exported))), files
    except (json.JSONDecodeError, KeyError, AttributeError, TypeError) as error:
        raise ValueError("Invalid typed catalog export") from error


def document_root(owner: Path, kinds: set[str]) -> Path:
    return (assets(owner) if "repository" in kinds else owner) / "docs"


def document_index(
    owners: list[tuple[Path, set[str]]], files: set[Path]
) -> dict[Path, list[Path]]:
    """Group the complete inventory once, without filtering by suffix or section."""
    groups: dict[Path, list[Path]] = {
        document_root(owner, kinds): [] for owner, kinds in owners
    }
    for path in sorted(files):
        # Include the name itself and every matching ancestor, not just the nearest.
        for folder in chain((path,), path.parents):
            if folder in groups:
                groups[folder].append(path)
    return groups


def check(root: Path) -> list[dict[str, str]]:
    return check_declarations(root, *inventory(root))


def check_declarations(
    root: Path,
    owners: list[tuple[Path, set[str]]],
    files: set[Path],
    sources: dict[str, list[str]] | None = None,
    *,
    observe: bool = False,
) -> list[dict[str, str]]:
    issues = []
    routes: list[dict[str, str]] = []
    # This is a structural precheck, not an ownership verdict. The
    # checkout comparison uses eng's verified suite roots (ENG-005).
    declared = {owner for owner, _ in owners}
    documents = document_index(owners, files)
    for owner, kinds in owners:
        issues.extend(
            inspect(
                root,
                files,
                owner,
                kinds,
                routes,
                declared,
                documents=documents,
                sources=sources,
                observe=observe,
            )
        )
    if issues:
        raise ValueError("\n".join(issues))
    return routes


def local(root: Path, base: Path, link: str) -> Path:
    """Do not let normalization erase a forbidden or nonexistent traversal."""
    route = Path(link)
    if route.anchor:
        raise ValueError(f"{base}: expected a relative document link: {link}")
    current = base
    for part in route.parts:
        if part == "..":
            directory = root / current
            if (
                not current.parts
                or directory.resolve() != directory
                or not directory.is_dir()
            ):
                raise ValueError(f"{base}: invalid directory traversal in {link}")
            current = current.parent
        else:
            current /= part
    return current


def present(root: Path, files: set[Path], path: Path) -> bool:
    file = root / path
    return path in files and file.resolve() == file and file.is_file()


def sections(file: Path) -> Iterator[tuple[str, list[str]]]:
    """Only unfenced level-two IDs declare obligations, never prose references."""
    key = ""
    body: list[str] = []
    for line in lines(file):
        if line.startswith("## "):
            if key:
                yield key, body
            heading = line[3:]
            key = heading if IDENTIFIER.fullmatch(heading) else ""
            body = []
        elif key:
            body.append(line)
    if key:
        yield key, body


def declarations(
    root: Path, files: set[Path], directory: Path, names: list[Path]
) -> dict[str, Path]:
    result: dict[str, Path] = {}
    for file in names:
        if (
            file.parent != directory
            or file.suffix != ".md"
            or not present(root, files, file)
        ):
            continue
        headings = list(sections(root / file))
        if (
            directory.name == "03-requirements"
            and file.name != "README.md"
            and not headings
        ):
            raise ValueError(f"{file}: declare at least one '## ID' requirement")
        for key, body in headings:
            if key in result:
                raise ValueError(
                    f"{file}: duplicate '## {key}' (also in {result[key]})"
                )
            if not any(line.strip() for line in body):
                raise ValueError(f"{file}: empty '## {key}'")
            result[key] = file
    return result


def has_heading(file: Path, anchor: str) -> bool:
    return any(
        re.sub(r"[^\w -]", "", line.lstrip("# ").lower()).replace(" ", "-") == anchor
        for line in lines(file)
        if re.match(r"^#{1,6} ", line)
    )


def bases(root: Path, files: set[Path], file: Path) -> list[str]:
    """Keep all explicit sources in order; the first is the legacy locator."""
    sources = []
    for line in lines(root / file):
        if line.startswith("## ") and IDENTIFIER.fullmatch(line[3:]):
            break
        if not line.startswith("Basis:"):
            continue
        body = line.removeprefix("Basis: ")
        rest = BASIS.sub("", body)
        if not BASIS.match(body) or "[" in rest or "]" in rest:
            raise ValueError(f"{file}: unsupported or missing Basis: link")
        for url in BASIS.findall(body):
            if url.startswith("https://"):
                if not re.search(r"/[a-f0-9]{40}(?:[a-f0-9]{24})?(?:/|#|$)", url):
                    raise ValueError(
                        f"{file}: pin the external basis or cite a local decision"
                    )
                sources.append(url)
                continue
            target, _, anchor = url.partition("#")
            path = local(root, file.parent, target)
            if path == file or not present(root, files, path):
                raise ValueError(f"{file}: unresolved Basis: {url}")
            if anchor and path.suffix == ".md" and not has_heading(root / path, anchor):
                raise ValueError(f"{file}: missing basis heading {url}")
            sources.append(path.as_posix() + (f"#{anchor}" if anchor else ""))
    if not sources:
        raise ValueError(
            f"{file}: missing or unresolved Basis: link before requirements"
        )
    return sources


# Outside blocks, consume a whole string or line comment before looking
# for another opener. Inside blocks, only the nesting delimiters matter.
TLA_TOKEN = re.compile(r'"(?:\\.|[^"\\\n])*"|\\\*.*|\(\*')
TLA_BLOCK = re.compile(r"\(\*|\*\)")


def tla_code(path: Path) -> str:
    """Keep code lines and token boundaries for structural name checks."""
    depth = 0
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = []
        start = 0
        while token := (TLA_BLOCK if depth else TLA_TOKEN).search(line, start):
            if not depth and start < token.start():
                parts.append(line[start : token.start()])
            if token[0] == "(*":
                depth += 1
            elif token[0] == "*)":
                depth -= 1
            elif token[0].startswith('"'):
                parts.append('""')
            start = token.end()
        if not depth:
            parts.append(line[start:])
        lines.append(" ".join(parts))
    if depth:
        raise ValueError(f"unterminated block comment in {path.name}")
    return "\n".join(lines)


def enabled(config: Path, prop: str) -> bool:
    # Only count enabled invariants/properties, never a comment or a constant.
    active = False
    # TLC directives, not newlines, delimit sections.
    for word in tla_code(config).split():
        if word in {"INVARIANT", "INVARIANTS", "PROPERTY", "PROPERTIES"}:
            active = True
        elif word in {
            "SPECIFICATION",
            "INIT",
            "NEXT",
            "CONSTANT",
            "CONSTANTS",
            "CONSTRAINT",
            "CONSTRAINTS",
            "SYMMETRY",
            "VIEW",
            "CHECK_DEADLOCK",
            "ACTION_CONSTRAINT",
            "ACTION_CONSTRAINTS",
            "TYPE",
            "TYPE_CONSTRAINT",
            "ALIAS",
            "POSTCONDITION",
        }:
            active = False
        elif active and prop == word:
            return True
    return False


def refinement_files(route: dict[str, str]) -> list[str]:
    """Paths already checked by mapping, also for independent report comparison."""
    base = posixpath.dirname(route["acceptance"])
    return [
        posixpath.normpath(posixpath.join(base, link.partition("#")[0]))
        for link in BASIS.findall(route.get("refinement", ""))
        if not link.startswith(("https://", "http://", "#"))
    ]


def mapping(
    root: Path,
    files: set[Path],
    owner: Path,
    key: str,
    requirement: Path,
    record: Path,
    basis: str,
) -> dict[str, str]:
    body = dict(sections(root / record))[key]
    links = [m for line in body if (m := REFINES.fullmatch(line))]
    if len(links) != 1:
        raise ValueError("expected one 'Refines' link and implementation name")
    name, reference, symbol, destination, meaning = links[0].groups()
    target, _, fragment = reference.partition("#")
    if (
        name != key
        or fragment != key.lower()
        or local(root, record.parent, target) != requirement
    ):
        raise ValueError(f"link to {requirement}#{key.lower()}")
    code = local(root, record.parent, destination)
    if not present(root, files, code) or not re.search(
        rf"(?<!\w){re.escape(symbol)}(?!\w)",
        (root / code).read_text(encoding="utf-8-sig"),
    ):
        raise ValueError(f"missing implementation reference {code}: {symbol}")
    route = {
        "basis": basis,
        "requirement": f"{requirement.as_posix()}#{key.lower()}",
        "acceptance": f"{record.as_posix()}#{key.lower()}",
        "implementation": code.as_posix(),
        "symbol": symbol,
        "refinement": meaning,
    }
    if "](" in BASIS.sub("", meaning):
        raise ValueError("unsupported refinement link")
    for url in BASIS.findall(meaning):
        if url.startswith(("https://", "http://", "#")):
            continue
        reference, _, anchor = url.partition("#")
        related = local(root, record.parent, reference)
        if not present(root, files, related) or (
            anchor
            and related.suffix == ".md"
            and not has_heading(root / related, anchor)
        ):
            raise ValueError(f"unresolved refinement link {url}")
    methods = [line for line in body if line.startswith(("Predicate:", "TLA+:"))]
    if len(methods) != 1:
        raise ValueError("expected one TLA+ mapping or a justified Predicate")
    method = methods[0]
    if method.startswith("Predicate:") and method[10:].strip():
        return {**route, "predicate": method[10:].strip()}
    model = MODEL.fullmatch(method)
    if not model:
        raise ValueError("expected TLA+ operator and enabled property")
    operator, module, prop, config = model.groups()
    spec, cfg = local(root, record.parent, module), local(root, record.parent, config)
    if spec.parent != owner / "specs" or not present(root, files, spec):
        raise ValueError(f"missing owner model {spec}")
    source = tla_code(root / spec)
    if not re.search(rf"(?m)^{operator}\s*(?:\([^=\n]*\))?\s*==", source):
        raise ValueError(f"missing TLA+ operator {operator} in {spec}")
    if (
        cfg.parent != owner / "verification"
        or not present(root, files, cfg)
        or not enabled(root / cfg, prop)
    ):
        raise ValueError(f"missing enabled property {prop} in {cfg}")
    return {
        **route,
        "spec": spec.as_posix(),
        "operator": operator,
        "property": prop,
        "config": cfg.as_posix(),
    }


def inspect(
    root: Path,
    files: set[Path],
    owner: Path,
    kinds: set[str],
    routes: list[dict[str, str]] | None = None,
    declared: set[Path] | None = None,
    *,
    observe: bool = False,
    documents: dict[Path, list[Path]] | None = None,
    headings: dict[str, dict[str, str]] | None = None,
    sources: dict[str, list[str]] | None = None,
) -> Iterator[str]:
    docs = document_root(owner, kinds)
    directory = docs.parent
    index = docs / "README.md"
    if documents is None:
        documents = document_index([(owner, kinds)], files)
    names = documents[docs]
    for path in names:
        if path != index:
            parts = path.relative_to(docs).parts
            if len(parts) < 2 or parts[0] not in SECTIONS:
                yield f"{path}: use a standard documentation section"
    if not present(root, files, index):
        yield f"{index}: missing documentation index"
        return
    try:
        requirements = declarations(root, files, docs / "03-requirements", names)
        criteria = declarations(root, files, docs / "06-acceptance", names)
    except ValueError as error:
        yield str(error)
        return
    # The trace reader needs the two separate inventories even if a
    # producer loses an index row. It resolves suites against verified
    # scope facts itself; only the hook approximates with declared paths.
    if headings is not None:
        headings["requirements"] = {
            key: p.as_posix() for key, p in requirements.items()
        }
        headings["criteria"] = {key: p.as_posix() for key, p in criteria.items()}
    found: set[str] = set()
    identifiers: set[str] = set()
    for line in lines(root / index):
        if not (match := ENTRY.fullmatch(line)):
            if re.match(
                r"^- (?:app|lib|apm|component|group|joint-contract|repository):", line
            ):
                yield f"{index}: malformed acceptance route: {line}"
            continue
        kind, key, filename, fragment, witness, target, manual = match.groups()
        if kind not in kinds or key in identifiers:
            yield f"{index}: unexpected kind or repeated ID: {kind} {key}"
        found.add(kind)
        identifiers.add(key)
        record = docs / filename
        if fragment != key.lower() or criteria.get(key) != record:
            yield f"{index}: expected one '## {key}' in {record} and #{key.lower()}"
            continue
        if key not in requirements:
            yield f"{index}: missing requirement {key} under {docs}/03-requirements"
            continue
        method = {"manual": manual} if manual else {}
        if target:
            try:
                path = local(root, docs, target)
            except ValueError as error:
                yield f"{index}: {key}: {error}"
                continue
            if not observe and not any(
                path.is_relative_to(
                    (directory if scope == owner else assets(scope)) / "tests"
                )
                for scope in (owner, *owner.parents)
                if scope == owner or (declared is not None and scope in declared)
            ):
                yield (
                    f"{index}: {key} test {path} is outside the declared suites; "
                    "use tests/ of this owner, an enclosing owner or the repository"
                )
                continue
            if path.suffix not in TEST_SUFFIXES or not present(root, files, path):
                yield f"{index}: {key} needs a test file, not {target}"
                continue
            if path.suffix == ".py":
                try:
                    module = ast.parse((root / path).read_text(encoding="utf-8-sig"))
                except SyntaxError as error:
                    yield f"{path}: {error}"
                    continue
                if not any(
                    isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == witness
                    for node in ast.walk(module)
                ):
                    yield f"{index}: {key} missing test name {witness} in {path}"
                    continue
            method = {"test": path.as_posix(), "witness": witness}
        try:
            references = bases(root, files, requirements[key])
            links = mapping(
                root, files, directory, key, requirements[key], record, references[0]
            )
            if sources is not None:
                sources[links["requirement"]] = references
        except ValueError as error:
            yield f"{record}: {key}: {error}"
            continue
        if routes is not None:
            routes.append(
                {"owner": owner.as_posix(), "kind": kind, "id": key, **links, **method}
            )
    for key in sorted((requirements.keys() | criteria.keys()) - identifiers):
        yield f"{index}: unindexed {key} in {requirements.get(key) or criteria[key]}"
    for kind in sorted(kinds - found):
        yield f"{index}: missing '{kind}' acceptance route; see repo/docs/02-architecture/documentation-layout.md#acceptance-index"
