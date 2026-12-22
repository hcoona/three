"""Project a current, private .NET test report. The TRX never defines selection."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING
from xml.etree import ElementTree

if TYPE_CHECKING:
    from .ci import Verdict

NS = "{http://microsoft.com/schemas/VisualStudio/TeamTest/2010}"


class ReportTree(ElementTree.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("Unexpected DTD in a native report.")


def flat_report(run: ElementTree.Element) -> bool:
    """Check placement of evidence, not the contents of logs or attachments."""
    for table, entry in (
        ("Results", "UnitTestResult"),
        ("TestDefinitions", "UnitTest"),
    ):
        for group in run.findall(NS + table):
            if any(child.tag != NS + entry for child in group):
                return False
    # Compare element identities. Counting just direct children can hide a
    # second result or definition, including one with a different namespace.
    paths = (
        "Results",
        "Results/UnitTestResult",
        "TestDefinitions",
        "TestDefinitions/UnitTest",
        "TestDefinitions/UnitTest/Execution",
        "TestDefinitions/UnitTest/TestMethod",
        "ResultSummary",
        "ResultSummary/Counters",
    )
    for path in paths:
        tags = path.split("/")
        direct = run.findall("/".join(NS + tag for tag in tags))
        if run.findall(".//{*}" + tags[-1]) != direct:
            return False
    return run.find(".//{*}InnerResults") is None and run.find(".//{*}TestRun") is None


def inner_results(direct: list[ElementTree.Element]) -> Iterator[ElementTree.Element]:
    """Walk only result edges, never into another TestRun or embedded output."""
    pending = direct.copy()
    while pending:
        for child in pending.pop().findall(f"{NS}InnerResults/{NS}UnitTestResult"):
            yield child
            pending.append(child)


def project(
    job: Verdict, name: str, assembly: Path, runner: str, cases: list[str], data: bytes
) -> None:
    parser = ElementTree.XMLParser(target=ReportTree())
    try:
        parser.feed(data)
        document = parser.close()
    except (LookupError, UnicodeError) as exc:
        raise ValueError("Unsupported native test report encoding.") from exc
    if document.tag != NS + "TestRun":
        raise ValueError("Unknown native report format.")

    if not flat_report(document):
        job.gaps.add(name + " structure")

    # storage is lowercased even on Linux. Join each row to its exact
    # definition, not just to a plausible case or file somewhere in the run.
    key_field = "testName" if runner == "vstest" else "testId"
    definition_field = "name" if runner == "vstest" else "id"
    definitions: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for definition in document.findall(f"{NS}TestDefinitions/{NS}UnitTest"):
        executions = definition.findall(NS + "Execution")
        methods = definition.findall(NS + "TestMethod")
        if len(executions) != 1 or len(methods) != 1:
            job.gaps.add(name + " definition")
            continue
        key = (definition.get("id", ""), executions[0].get("id", ""))
        definitions[key].append(
            (methods[0].get("codeBase", ""), definition.get(definition_field, ""))
        )

    def binding(row: ElementTree.Element) -> tuple[tuple[str, str], str] | None:
        key = (row.get("testId", ""), row.get("executionId", ""))
        # A valid pair of IDs can belong to another case in this same DLL.
        item = row.get(key_field, "")
        if not all(key) or not item or definitions.get(key) != [(str(assembly), item)]:
            return None
        return key, item

    rows = set()
    observed = set()
    direct = document.findall(f"{NS}Results/{NS}UnitTestResult")
    for row in direct:
        match = binding(row)
        if match is None:
            job.gaps.add(name + " definition")
            continue
        key, item = match
        observed.add(key)
        rows.add((key, item, row.get("outcome", "").lower()))

    # Diagnostic failures contribute to the case, not to reconciliation
    # of the direct rows, their definitions or the run summary.
    outcomes = {(item, state) for _, item, state in rows}
    for child in inner_results(direct):
        if child.get("outcome", "").lower() == "failed" and (match := binding(child)):
            outcomes.add((match[1], "failed"))
    job.coverage(name, cases, outcomes)
    if (
        len(document.findall(NS + "Results")) != 1
        or len(document.findall(NS + "TestDefinitions")) != 1
        or observed != definitions.keys()
        or len(rows) != len(observed)
    ):
        job.gaps.add(name + " definition")

    summaries = document.findall(NS + "ResultSummary")
    counts = Counter(state for _, _, state in rows)
    expected = {
        "total": len(rows),
        "executed": len(rows),
        "passed": counts["passed"],
        "failed": counts["failed"],
    }
    if len(summaries) != 1:
        job.gaps.add(name + " summary")
        return
    outcome = summaries[0].get("outcome")
    counters = summaries[0].findall(NS + "Counters")
    if (
        outcome == "Failed"
        and not counts["failed"]
        and name + " definition" not in job.gaps
    ):
        job.failures.add(name + " summary")
    if (
        outcome != ("Failed" if counts["failed"] else "Completed")
        or len(counters) != 1
        or any(counters[0].get(k) != str(v) for k, v in expected.items())
        or any(v != "0" for k, v in counters[0].items() if k not in expected)
    ):
        job.gaps.add(name + " summary")
