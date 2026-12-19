"""Read selected .NET runners' source observations, never infer them from names."""

import json
from pathlib import Path

from .trace_input import unique

MESSAGE = "TestRequestSender.OnDiscoveryMessageReceived: Received message: "


def relative(root: Path, value: str) -> str:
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
                    "Version": 7,
                    "MessageType": "TestDiscovery.TestFound",
                    "Payload": list(batch),
                } if not complete:
                    pass
                case {
                    "Version": 7,
                    "MessageType": "TestDiscovery.Completed",
                    "Payload": {
                        "IsAborted": False,
                        "TotalTests": int(count),
                        "LastDiscoveredTests": final,
                    },
                } if (
                    not complete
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


def mtp(root: Path, discovery: Path, expected: list[str]) -> dict[str, dict[str, str]]:
    locations = {}
    try:
        cases = json.loads(discovery.read_bytes(), object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise ValueError("Invalid MTP discovery envelope.") from error
    if not isinstance(cases, list):
        raise ValueError("Invalid MTP discovery records.")
    for case in cases:
        match case:
            case {
                "uid": str(uid),
                "type": {"methodName": str(name)},
                "location": {"file": str(path)},
            } if uid not in locations:
                locations[uid] = {"file": relative(root, path), "method": name}
            case _:
                raise ValueError("Missing or ambiguous MTP source observation.")
    if set(locations) != set(expected):
        raise ValueError("MTP source observations do not cover discovery.")
    return locations
