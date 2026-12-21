"""CI-002: native source observations qualify an exact witness, not its neighbor."""

import json
import subprocess
from pathlib import Path

import pytest

from repo.scripts import assessment, ci, native_locations
from scopes.eng.tests.test_dotnet_execution import calls, setup


@pytest.mark.parametrize(
    "fault",
    [
        "omitted",
        "duplicate",
        "changed",
        "wrong-method",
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
    elif fault == "wrong-method":
        first["Payload"][0]["FullyQualifiedName"] = "Prices.Quote.Write"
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
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, eng_assembly: Path
) -> None:
    source = "Shop/tests/Prices/Quote.cs"
    name = "native Prices [net11.0]"
    verdict = ci.Verdict(
        routes=[{"owner": "Shop", "id": "PRICE-001", "test": source, "witness": "Read"}]
    )
    verdict.inputs[name] = [source]

    native_probe(tmp_path, monkeypatch, eng_assembly, verdict, name)
    verdict.bind()
    assert verdict.dotnet_executions[name]["admitted"]
    assert verdict.exits[name] == 1
    assert verdict.failures == {name, "eng " + name, name + " Prices.Read"}
    assert verdict.gaps == {
        name + " source locations",
        f"Shop PRICE-001 test {source}::Read",
    }
    assert not verdict.requirements[0]["checks"]


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "file",
        "methodName",
        "location",
        "type",
        "displayName",
        "missing",
        "title",
        "noTitle",
        "blankMethod",
        "invalidFile",
        "invalidMethod",
    ],
)
def test_mtp_original_discovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str, eng_assembly: Path
) -> None:
    name = "native Prices [net11.0]"
    source = "Shop/tests/Prices/Quote.cs"
    other = "Shop/tests/Prices/Other.cs"
    verdict = ci.Verdict(
        routes=[{"owner": "Shop", "id": "PRICE-001", "test": source, "witness": "Read"}]
    )
    verdict.inputs[name] = [source, other]
    case = {
        "uid": "selected",
        "displayName": "Prices.Read",
        "type": {"methodName": "Read"},
        "location": {"file": str(tmp_path / "target/working copy" / source)},
    }
    if fault == "missing":
        del case["location"]
    if fault == "title":
        case["displayName"] = "Reader.Write(other)"
    if fault == "noTitle":
        del case["displayName"]
    if fault == "blankMethod":
        case["type"] = {"methodName": " "}
    if fault == "invalidFile":
        case["location"] = {"file": str(tmp_path / "target/working copy/\ud800.cs")}
    if fault == "invalidMethod":
        case["type"] = {"methodName": "\ud800"}
    packet = json.dumps({"schemaVersion": 1, "tests": [case]})
    if fault in {"file", "methodName", "location", "type", "displayName"}:
        # A last-value-wins parse would retain only the claimed evidence.
        first = {
            "file": str(tmp_path / "target/working copy" / other),
            "methodName": "Write",
            "type": {"methodName": "Write"},
            "location": {"file": str(tmp_path / "target/working copy" / other)},
            "displayName": "Prices.Write",
        }[fault]
        key = json.dumps(fault) + ":"
        assert packet.count(key) == 1
        packet = packet.replace(key, key + json.dumps(first) + "," + key)

    native_probe(tmp_path, monkeypatch, eng_assembly, verdict, name, packet.encode())
    verdict.bind()
    saved = json.loads(
        verdict.save(tmp_path / "saved.json", {"attempt": "one"}).read_bytes()
    )
    assert saved["dotnetExecutions"][name]["admitted"]
    assert saved["selected"][name] == ["selected"]
    assert saved["outcomes"][name] == {"selected": ["failed"]}
    assert saved["exits"][name] == 1 and saved["failures"] == sorted(
        [name, "eng " + name, name + " selected"]
    )
    if fault in {"none", "title", "noTitle"}:
        assert not saved["gaps"]
        assert verdict.ledger.references == {
            name: assessment.digest(assessment.encode(saved["nativeLocations"][name]))
        }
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
    data: bytes, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, eng_assembly: Path
) -> None:
    verdict = ci.Verdict()
    with pytest.raises(ValueError, match="Invalid MTP discovery schema or selection"):
        native_probe(
            tmp_path,
            monkeypatch,
            eng_assembly,
            verdict,
            "native Prices [net11.0]",
            data,
        )
    assert not verdict.selections and not verdict.exits
    assert any("--list-tests" in cmd for _, cmd in calls(tmp_path / "target"))
    assert not any("--report-trx" in cmd for _, cmd in calls(tmp_path / "target"))


def native_probe(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    eng_assembly: Path,
    job: ci.Verdict,
    name: str,
    packet: bytes | None = None,
):
    # Exercise native selection, admission, actual command and report projection.
    order, env = setup(
        tmp_path / "target", eng_assembly, "vstest" if packet is None else "mtp"
    )
    root = Path(order["checkout"])
    work = Path(order["directory"])
    for file in ("selection.json", "listing.txt", "names.txt"):
        (work / file).unlink(missing_ok=True)
    if packet is not None:
        source = tmp_path / "packet.json"
        source.write_bytes(packet)
        env.update(NET_PACKET=str(source), NET_UID="selected")
    for key in ("PATH", "REAL_HOST", "NET_LOG", "NET_PACKET", "NET_UID"):
        if key in env:
            monkeypatch.setenv(key, env[key])
    monkeypatch.setenv("NET_FAULT", "failed")
    target = {
        k: order[k]
        for k in (
            "assembly",
            "framework",
            "runner",
            "targetHash",
            "payloadHash",
            "directory",
        )
    }
    target["build"] = {"hash": order["buildHash"]}
    order["restore"] = {"hash": order["restoreHash"]}
    communicate = subprocess.Popen.communicate

    def before(process, *args, **kwargs):
        if process.args[2:] == ["execute", "dotnet"]:
            assert job.selections[name] == (
                ["Prices.Read"] if packet is None else ["selected"]
            )
            assert name not in job.exits
        return communicate(process, *args, **kwargs)

    monkeypatch.setattr(subprocess.Popen, "communicate", before)
    ci.native_suite(
        root,
        work,
        job,
        name,
        Path(order["assembly"]),
        packet is None,
        order,
        target,
        (eng_assembly, ci.build_info(eng_assembly)),
    )
    if name + " selection" not in job.gaps:
        assert job.dotnet_executions[name]["admitted"]
    commands = [cmd for cwd, cmd in calls(tmp_path / "target") if cwd == str(root)]
    if packet is None:
        assert any(
            "--ListFullyQualifiedTests" in cmd
            and f"--Diag:{work / 'discovery.log'}" in cmd
            for cmd in commands
        )
    else:
        assert [
            order["host"]["path"],
            order["assembly"],
            "--list-tests",
            "json",
        ] in commands


def test_mtp_duplicate_rows_preserve_other_failures(
    tmp_path: Path, eng_assembly: Path, monkeypatch: pytest.MonkeyPatch
):
    name = "native Prices [net11.0]"
    job = ci.Verdict()
    packet = b'{"schemaVersion":1,"tests":[{"uid":"repeat"},{"uid":"selected"},{"uid":"repeat"}]}'
    with job.checking(name):
        native_probe(tmp_path, monkeypatch, eng_assembly, job, name, packet)
    assert job.gaps and job.exits.get(name) == 1
    assert job.failures == {name, name + " selected"}
    assert (
        not job.dotnet_executions[name]["admitted"] and "eng " + name not in job.exits
    )
    assert sum("--report-trx" in cmd for _, cmd in calls(tmp_path / "target")) == 1
