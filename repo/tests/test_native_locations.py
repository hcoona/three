"""CI-002: native source observations qualify an exact witness, not its neighbor."""

import json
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

    def read():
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
        return native_locations.vstest(tmp_path, log, assembly, [a, b])

    valid = read()
    assert set(valid) == {a, b}
    suite = "native Prices [net11.0]"
    verdict = ci.Verdict(native_locations={suite: valid})
    verdict.inputs[suite] = [other, file]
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
    else:
        first["Version"] = 6
    with pytest.raises(ValueError):
        read()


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

    def run(root, work, app, *, locate):
        assert locate and app == assembly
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
