"""Read selected .NET runners' source observations, never infer them from names."""

import json
from dataclasses import dataclass
from pathlib import Path

from .trace_input import unique

MESSAGE = "TestRequestSender.OnDiscoveryMessageReceived: Received message: "


def relative(root: Path, value: str) -> str:
    # JSON can carry an unpaired surrogate. It is not a source path.
    value.encode("utf-8")
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or not path.is_relative_to(root):
        raise ValueError(f"Unusable native source location: {value!r}")
    return path.relative_to(root).as_posix()


def vstest(
    root: Path, log: Path, assembly: Path, expected: list[str]
) -> dict[str, dict[str, str]]:
    """Join version 7 discovery batches to the independently selected row names."""
    locations = {}
    complete = False
    with log.open(encoding="utf-8-sig") as stream:
        for line in stream:
            _, marker, packet = line.partition(MESSAGE)
            if not marker:
                continue
            try:
                event = json.loads(packet, object_pairs_hook=unique)
            except (ValueError, RecursionError) as error:
                raise ValueError("Invalid VSTest discovery envelope.") from error
            match event:
                case {
                    "Version": int(7),
                    "MessageType": "TestDiscovery.TestFound",
                    "Payload": list(batch),
                } if not complete:
                    pass
                case {
                    "Version": int(7),
                    "MessageType": "TestDiscovery.Completed",
                    "Payload": {
                        "IsAborted": False,
                        "TotalTests": count,
                        "LastDiscoveredTests": final,
                    },
                } if (
                    not complete
                    and type(count) is int
                    and count == len(expected)
                    and (final is None or isinstance(final, list))
                ):
                    batch = [] if final is None else final
                    complete = True
                case {"MessageType": str(kind)} if not kind.startswith(
                    "TestDiscovery."
                ):
                    continue
                case _:
                    raise ValueError("Invalid or incomplete VSTest discovery message.")
            for row in batch:
                match row:
                    case {
                        "DisplayName": str(name),
                        "FullyQualifiedName": str(method),
                        "Source": str(binary),
                        "CodeFilePath": str(path),
                    } if (
                        name not in locations
                        and Path(binary) == assembly
                        and name.partition("(")[0] == method
                    ):
                        locations[name] = {
                            "file": relative(root, path),
                            "method": method.split(".")[-1],
                        }
                    case _:
                        raise ValueError(
                            "Missing or ambiguous VSTest source observation."
                        )
    if not complete or set(locations) != set(expected):
        raise ValueError("VSTest source observations do not cover discovery.")
    return locations


@dataclass
class MtpDiscovery:
    cases: list[dict]
    ambiguous: bool


def discover_mtp(data: bytes) -> MtpDiscovery:
    """Reject ambiguous selection; keep usable UIDs even without metadata."""
    ambiguous = False

    def fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
        nonlocal ambiguous
        result = {}
        for key, value in pairs:
            if key in result:
                # Never select either value, even if they happen to agree.
                ambiguous = True
                value = None
            result[key] = value
        return result

    try:
        document = json.loads(data, object_pairs_hook=fields)
    except (ValueError, RecursionError) as error:
        raise ValueError("Invalid MTP discovery envelope.") from error
    match document:
        case {"schemaVersion": version, "tests": list(cases)} if (
            type(version) is int and version == 1
        ):
            if all(
                isinstance(case, dict)
                and isinstance(case.get("uid"), str)
                and case["uid"].strip()
                for case in cases
            ):
                return MtpDiscovery(cases, ambiguous)
    raise ValueError("Invalid MTP discovery schema or selection.")


def mtp(
    root: Path, discovery: MtpDiscovery, expected: list[str]
) -> dict[str, dict[str, str]]:
    if discovery.ambiguous:
        raise ValueError("Duplicate fields in MTP discovery.")
    locations = {}
    for case in discovery.cases:
        match case:
            case {
                "uid": str(uid),
                "type": {"methodName": str(name)},
                "location": {"file": str(path)},
            } if uid not in locations and name.strip():
                name.encode("utf-8")
                locations[uid] = {"file": relative(root, path), "method": name}
            case _:
                raise ValueError("Missing or ambiguous MTP source observation.")
    if set(locations) != set(expected):
        raise ValueError("MTP source observations do not cover discovery.")
    return locations
