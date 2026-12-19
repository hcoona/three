"""CI-002: native source observations qualify an exact witness, not its neighbor."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import ci, native_locations


@pytest.mark.parametrize(
    "fault",
    [
        "omitted",
        "duplicate",
        "changed",
        "assembly",
        "missing",
        "aborted",
        "late",
        "incomplete",
        "count",
        "boolean-count",
        "noninteger-protocol",
        "protocol",
    ],
)
def test_vstest_discovery_sources(fault: str, tmp_path: Path) -> None:
    assembly = tmp_path / "Prices.dll"
    log = tmp_path / "messages.log"
    a, b = ["Prices.Quote.Read(x: 1)", "Prices.Quote.Read(x: 2)"]
    file = "Shop/tests/Prices/Quote.cs"
    other = "Shop/tests/Prices/Other.cs"
    row = {
        "Source": str(assembly),
        "FullyQualifiedName": "Prices.Quote.Read",
        "CodeFilePath": str(tmp_path / file),
    }
    first: dict = {
        "Version": 7,
        "MessageType": "TestDiscovery.TestFound",
        "Payload": [{**row, "DisplayName": a}],
    }
    last: dict = {
        "Version": 7,
        "MessageType": "TestDiscovery.Completed",
        "Payload": {
            "TotalTests": 2,
            "IsAborted": False,
            "LastDiscoveredTests": [{**row, "DisplayName": b}],
        },
    }
    packets = [first, last]

    def read(expected: list[str]):
        log.write_text(
            "header\n"
            + "".join(
                "TpTrace Verbose: 0 : "
                + native_locations.MESSAGE
                + json.dumps(p)
                + "\n"
                for p in packets
            )
        )
        return native_locations.vstest(tmp_path, log, assembly, expected)

    valid = read([a, b])
    assert set(valid) == {a, b}
    suite = "native Prices [net11.0]"
    verdict = ci.Verdict(native_locations={suite: valid})
    verdict.inputs[suite] = [other, file]
    verdict.select(suite, [a, b])
    verdict.coverage(suite, [a, b], [(a, "passed"), (b, "passed")])
    assert verdict.cases_for(file, "Read", "missing") == {suite: [a, b]}
    assert verdict.cases_for(other, "Read", "wrong source") == {}
    if fault == "omitted":
        first["Payload"].clear()
    elif fault == "duplicate":
        packets.insert(0, first)
    elif fault == "changed":
        first["Payload"][0]["DisplayName"] = "Prices.Quote.Read(x: 3)"
    elif fault == "assembly":
        first["Payload"][0]["Source"] = str(tmp_path / "Another.dll")
    elif fault == "missing":
        del first["Payload"][0]["CodeFilePath"]
    elif fault == "aborted":
        last["Payload"]["IsAborted"] = True
    elif fault == "late":
        packets.reverse()
    elif fault == "incomplete":
        packets.pop()
    elif fault == "count":
        last["Payload"]["TotalTests"] = 1
    elif fault == "boolean-count":
        packets.pop(0)
        last["Payload"]["TotalTests"] = 1
        assert read([b]) == {b: valid[b]}
        last["Payload"]["TotalTests"] = True
        with pytest.raises(ValueError):
            read([b])
        return
    elif fault == "noninteger-protocol":
        first["Version"] = 7.0
    else:
        first["Version"] = 6
    with pytest.raises(ValueError):
        read([a, b])


def test_unavailable_location_preserves_native_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = "Shop/tests/Prices/Quote.cs"
    name = "native Prices [net11.0]"
    assembly = tmp_path / "Prices.dll"
    assembly.touch()
    verdict = ci.Verdict(
        routes=[{"owner": "Shop", "id": "PRICE-001", "test": source, "witness": "Read"}]
    )
    verdict.inputs[name] = [source]

    def run(root, work, app, *, locate, select):
        assert locate and app == assembly
        select(["Prices.Read"])
        (work / "tests.trx").write_text(
            '<TestRun><Results><UnitTestResult testName="Prices.Read" outcome="Failed"/></Results></TestRun>'
        )
        return ["Prices.Read"], 1

    monkeypatch.setattr(ci, "vstest", run)
    ci.native_suite(tmp_path, tmp_path, verdict, name, assembly, True)
    verdict.bind()
    assert verdict.exits[name] == 1
    assert verdict.failures == {name, name + " Prices.Read"}
    assert verdict.gaps == {
        name + " source locations",
        f"Shop PRICE-001 test {source}::Read",
    }
    assert not verdict.requirements[0]["checks"]


@pytest.mark.parametrize(
    "fault",
    ["none", "file", "methodName", "location", "type", "displayName", "missing"],
)
def test_mtp_original_discovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    name = "native Prices [net11.0]"
    source = "Shop/tests/Prices/Quote.cs"
    other = "Shop/tests/Prices/Other.cs"
    assembly = tmp_path / "Prices.dll"
    assembly.touch()
    verdict = ci.Verdict(
        routes=[{"owner": "Shop", "id": "PRICE-001", "test": source, "witness": "Read"}]
    )
    verdict.inputs[name] = [source, other]
    case = {
        "uid": "selected",
        "displayName": "Prices.Read",
        "type": {"methodName": "Read"},
        "location": {"file": str(tmp_path / source)},
    }
    if fault == "missing":
        del case["location"]
    packet = json.dumps({"schemaVersion": 1, "tests": [case]})
    if fault not in {"none", "missing"}:
        # A last-value-wins parse would retain only the claimed evidence.
        first = {
            "file": str(tmp_path / other),
            "methodName": "Write",
            "type": {"methodName": "Write"},
            "location": {"file": str(tmp_path / other)},
            "displayName": "Prices.Write",
        }[fault]
        key = json.dumps(fault) + ":"
        assert packet.count(key) == 1
        packet = packet.replace(key, key + json.dumps(first) + "," + key)

    def discover(command, *, cwd):
        assert (
            command == ["dotnet", assembly, "--list-tests", "json"] and cwd == tmp_path
        )
        return packet.encode()

    def run(command, *, cwd):
        assert command[:2] == ["dotnet", assembly] and cwd == tmp_path
        assert verdict.selections[name] == ["selected"] and name not in verdict.exits
        (tmp_path / "tests.trx").write_text(
            '<TestRun><Results><UnitTestResult testId="selected" outcome="Failed"/></Results></TestRun>'
        )
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(subprocess, "check_output", discover)
    monkeypatch.setattr(subprocess, "run", run)
    ci.native_suite(tmp_path, tmp_path, verdict, name, assembly, False)
    verdict.bind()
    saved = json.loads(
        verdict.save(tmp_path / "saved.json", {"attempt": "one"}).read_bytes()
    )
    assert saved["selected"][name] == ["selected"]
    assert saved["outcomes"][name] == {"selected": ["failed"]}
    assert saved["exits"][name] == 1 and saved["failures"] == [name, name + " selected"]
    if fault == "none":
        assert not saved["gaps"]
        assert saved["requirements"][0]["checks"] == {name: ["selected"]}
        assert saved["nativeLocations"][name]["selected"] == {
            "file": source,
            "method": "Read",
        }
    else:
        assert "nativeLocations" not in saved
        assert not saved["requirements"][0]["checks"]
        assert set(saved["gaps"]) == {
            name + " source locations",
            f"Shop PRICE-001 test {source}::Read",
        }


@pytest.mark.parametrize(
    "data",
    [
        b'{"schemaVersion":1,"tests":[{"uid":"first","uid":"last"}]}',
        b'{"schemaVersion":1,"tests":[],"tests":[{"uid":"last"}]}',
        b'{"schemaVersion":2,"schemaVersion":1,"tests":[{"uid":"last"}]}',
        b'{"schemaVersion":true,"tests":[{"uid":"last"}]}',
    ],
    ids=["uid", "tests", "version", "boolean"],
)
def test_mtp_ambiguous_selection(
    data: bytes, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(subprocess, "check_output", lambda *args, **kwargs: data)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: pytest.fail("ran ambiguous selection"),
    )
    with pytest.raises(ValueError):
        ci.mtp(
            tmp_path,
            tmp_path,
            tmp_path / "Prices.dll",
            select=lambda _: pytest.fail("invalid selection"),
        )
