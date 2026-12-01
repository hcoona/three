# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Project controlled Official Chrome and GitHub job envelopes."""

import hashlib
import json
from pathlib import Path, PurePosixPath

_SERVER_ERROR_CLASS = 5
_COMMIT_HEX_LENGTH = 40
_CHROME_WRITE_STEPS = 2


class IncompleteEvidence(ValueError):  # noqa: N818 - replay driver interface
    """A required capture member is missing or malformed."""


_REQUIRED = {
    ("prepare", "prepare-browser-store"),
    ("observe", "observe-browser-store"),
    ("observe", "observe-github-anchor"),
    ("anchor-gate", "may-publish-github-anchor"),
    ("verify", "observe-browser-store"),
    ("verify", "observe-github-anchor"),
    ("verify", "complete-browser-store"),
}
_PRIMARY = ("publish", "publish-browser-store")
_ANCHOR = ("publish-anchor", "publish-github-anchor")
_GATE = ("anchor-gate", "may-publish-github-anchor")
_DONE = ("verify", "complete-browser-store")
_STATES = {
    "Absent": "missing",
    "Unobserved": "unknown",
    "Unknown": "unknown",
    "Conflict": "conflict",
    "Accepted": "version-received",
    "Exact": "served-originals",
}


def project(
    run_dir: Path, run_number: int
) -> tuple[list[dict], list[dict], object]:
    """Return both ordered frame streams and the recovery identity."""
    try:
        return _project(run_dir, run_number)
    except IncompleteEvidence:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        msg = f"{run_dir}: {error}"
        raise IncompleteEvidence(msg) from error


# Keep the checks in workflow order so a mismatched receipt does not invalidate
# an earlier observation frame.
def _project(  # noqa: C901, PLR0912, PLR0915
    run_dir: Path, run_number: int
) -> tuple[list[dict], list[dict], object]:
    def read(name: str) -> dict | list:
        return json.loads((run_dir / name).read_text(encoding="utf-8"))

    boundaries = read("boundaries.json")
    rows = {(row["job"], row["action"]): row for row in boundaries}
    if (
        len(boundaries) != len(rows)
        or not rows.keys() >= _REQUIRED
        or rows.keys() - (_REQUIRED | {_PRIMARY, _ANCHOR})
    ):
        msg = "unsupported or incomplete job journal"
        raise IncompleteEvidence(msg)
    gate = (run_dir / "gate.txt").read_text(encoding="utf-8").strip()
    if gate not in {"true", "false"}:
        msg = "anchor gate verdict is missing or malformed"
        raise IncompleteEvidence(msg)

    prepared = read("preparation.json")
    package = prepared["prepared"]
    subject = package["subject"]
    target = prepared["target"]
    anchor = package["anchor"]
    primary_file = _single(package["files"])
    anchor_file = _single(anchor["assets"])
    primary_initial = read("primary-initial.json")
    anchor_initial = read("anchor-initial.json")
    primary_final = read("primary-final.json")
    anchor_final = read("anchor-final.json")
    outcome = read("outcome.json")
    publication = read("primary-publication.json") if _PRIMARY in rows else None
    anchor_publication = (
        read("anchor-publication.json") if _ANCHOR in rows else None
    )
    bound = True

    def require(condition: bool) -> None:  # noqa: FBT001 (predicate)
        nonlocal bound
        bound &= bool(condition)

    require((_ANCHOR in rows) == (gate == "true"))
    require(
        subject["channel"] == "official"
        and subject["dryRun"] is False
        and subject["selectedRef"] == "refs/heads/main"
        and subject["destination"] == target["store"] == "chrome-web-store"
        and isinstance(subject["revision"], str)
        and len(subject["revision"]) == _COMMIT_HEX_LENGTH
        and bool(target["item"])
        and bool(target["publisher"])
        and not prepared["errors"]
        and bool(prepared["commands"])
    )
    required_build = [
        "native-input",
        "build",
        "contents",
        "consumer",
        "original-bytes",
    ]
    require(_checks(package, required_build, "Passed"))
    for key in ("build", "output", "kind", "path", "size", "sha256"):
        require(primary_file[key] == anchor_file[key])
    require(primary_file["name"] == subject["unit"])
    tag = f"release/{subject['unit']}/v{anchor_file['version']}"
    expected_name = f"{subject['unit']}-{anchor_file['version']}-chrome.zip"
    require(anchor_file["name"] == expected_name)
    require(
        all(
            command["result"]["termination"] == "Exited"
            and command["result"]["exitCode"] == 0
            and command["result"]["error"] is None
            for command in prepared["commands"]
        )
    )
    require(
        package["releaseNotes"] == anchor["releaseNotes"]
        and bool(anchor["releaseNotes"])
    )
    for file in (primary_file, anchor_file):
        coordinate = PurePosixPath(file["path"])
        if (
            file["path"] != "originals/" + expected_name
            or coordinate.parts
            != (
                "originals",
                expected_name,
            )
            or "\\" in file["path"]
            or "/" in expected_name
        ):
            require(condition=False)
            continue
        original = run_dir.joinpath(*coordinate.parts)
        if original.is_symlink() or not original.resolve().is_relative_to(
            run_dir.resolve()
        ):
            require(condition=False)
            continue
        data = original.read_bytes()
        require(
            len(data) == file["size"]
            and hashlib.sha256(data).hexdigest() == file["sha256"]
        )

    def observation(envelope: dict, *, is_anchor: bool) -> str:
        value = envelope["observation"]
        expected = anchor_file if is_anchor else primary_file
        observed = _single(value["files"])
        state = _STATES[observed["state"]]
        require(value["subject"] == subject)
        require(
            all(
                observed[field] == expected[field]
                for field in ("output", "name", "version")
            )
        )
        status = "Failed" if state in {"unknown", "conflict"} else "Passed"
        require(
            _checks(
                value,
                ["release-identity" if is_anchor else "store-status"],
                status,
            )
        )
        if is_anchor:
            require(
                envelope["container"]
                in {"Missing", "Present", "Conflict", "Unknown"}
            )
            if state == "served-originals":
                require(
                    envelope["container"] == "Present"
                    and observed["size"] == expected["size"]
                    and observed["sha256"] == expected["sha256"]
                )
        else:
            require(envelope["storeTarget"] == target)
            require(
                {
                    "Absent": "missing",
                    "Received": "version-received",
                    "InReview": "version-received",
                    "Published": "version-received",
                    "Unknown": "unknown",
                    "Conflict": "conflict",
                }.get(envelope["storeState"])
                == state
                and observed["size"] is None
                and observed["sha256"] is None
            )
        return state

    pre = observation(primary_initial, is_anchor=False)
    anchor_pre = observation(anchor_initial, is_anchor=True)
    require(
        [row["action"] for row in boundaries if row["job"] == "observe"]
        == ["observe-browser-store", "observe-github-anchor"]
    )
    initial_bound = bound
    require(
        [row["action"] for row in boundaries if row["job"] == "verify"]
        == [
            "observe-browser-store",
            "observe-github-anchor",
            "complete-browser-store",
        ]
    )
    final_obs = observation(primary_final, is_anchor=False)
    anchor_final_obs = observation(anchor_final, is_anchor=True)

    def receipt(
        key: tuple[str, str], envelope: dict | None, *, is_anchor: bool
    ) -> tuple[list, str]:
        filename = (
            "anchor-publication.json"
            if is_anchor
            else "primary-publication.json"
        )
        if envelope is None:
            require(not (run_dir / filename).exists())
            return [], ""
        require(envelope["subject"] == subject)
        refreshed = observation(envelope["before"], is_anchor=is_anchor)
        if envelope["after"] is not None:
            observation(envelope["after"], is_anchor=is_anchor)
        writes = rows[key]["writes"]
        steps = envelope["steps"]
        require(len(writes) == len(steps))
        cmds = []
        for step, write in zip(steps, writes, strict=False):
            success = step["succeeded"] is True and step["acknowledged"] is True
            require(write["accepted"] is success)
            require(not step["cancelled"] and not step["maskForwardingFailed"])
            if is_anchor:
                action = {
                    ("container", "release"): ("create", tag, "op0"),
                    ("upload", anchor_file["output"]): (
                        "upload",
                        anchor_file["name"],
                        "op1",
                    ),
                }.get((step["kind"], step["target"]))
            else:
                action = {
                    ("store", "upload"): ("upload", anchor_file["name"], "op1"),
                    ("store", "publish"): (
                        "publish",
                        primary_file["version"],
                        "op1",
                    ),
                }.get((step["kind"], step["target"]))
            require(action is not None)
            if action is None:
                continue
            verb, target_name, op = action
            require(
                (write["destination"], write["action"], write["target"])
                == ("anchor" if is_anchor else "primary", verb, target_name)
            )
            response = (step.get("command") or {}).get("exitCode")
            status = (
                "acknowledged"
                if success
                else "ambiguous"
                if isinstance(response, int)
                and response // 100 == _SERVER_ERROR_CLASS
                else "failed"
            )
            cmds.append([op, status])
        if not is_anchor and cmds:
            sequence = [(step["kind"], step["target"]) for step in steps]
            require(
                sequence
                in [
                    [("store", "upload")],
                    [("store", "upload"), ("store", "publish")],
                ]
            )
            cmds = [
                [
                    "op1",
                    "acknowledged"
                    if len(cmds) == _CHROME_WRITE_STEPS
                    and all(status == "acknowledged" for _, status in cmds)
                    else "ambiguous"
                    if any(status == "ambiguous" for _, status in cmds)
                    else "failed",
                ]
            ]
        require((rows[key]["exit"] == 0) == (not envelope["errors"]))
        return cmds, refreshed

    cmds, refresh = receipt(_PRIMARY, publication, is_anchor=False)
    anchor_cmds, anchor_refresh = receipt(
        _ANCHOR, anchor_publication, is_anchor=True
    )
    pids = {}
    for key, row in rows.items():
        job = row["job"]
        require(pids.setdefault(job, row["pid"]) == row["pid"])
        if key not in {_PRIMARY, _ANCHOR}:
            require(not row["writes"])
        if key not in {_PRIMARY, _ANCHOR, _DONE}:
            require(row["exit"] == 0)
        require(
            type(row["primaryReceipt"]) is bool
            and type(row["anchorReceipt"]) is bool
        )
    require(len(set(pids.values())) == len(pids))
    require(
        rows.get(_PRIMARY, {}).get("primaryReceipt", False)
        == (publication is not None)
    )
    require(
        rows.get(_ANCHOR, {}).get("anchorReceipt", False)
        == (anchor_publication is not None)
    )

    def delivery(
        issue: dict | None, receipt_name: str, flag: str, output_key: str
    ) -> str:
        path = run_dir / "verify-receipts" / receipt_name
        delivered = rows[_DONE][flag]
        require(path.is_file() == delivered)
        require(
            all(
                row[flag] == delivered
                for row in boundaries
                if row["job"] == "verify"
            )
        )
        if delivered:
            if not path.is_file():
                msg = f"missing transferred {receipt_name}"
                raise IncompleteEvidence(msg)
            require(
                issue is not None
                and path.read_bytes() == (run_dir / receipt_name).read_bytes()
                and outcome[output_key] == issue
            )
        else:
            require(outcome.get(output_key) is None)
        return _delivery(issue, received=delivered)

    primary_delivery = delivery(
        publication, "primary-publication.json", "primaryReceipt", "publication"
    )
    anchor_delivery = delivery(
        anchor_publication,
        "anchor-publication.json",
        "anchorReceipt",
        "anchorPublication",
    )
    gate_delivery = _delivery(
        publication, received=rows[_GATE]["primaryReceipt"]
    )
    if _ANCHOR in rows:
        require(
            rows[_ANCHOR]["primaryReceipt"] == rows[_GATE]["primaryReceipt"]
        )
    require(
        outcome["outcome"]["subject"]
        == outcome["anchorOutcome"]["subject"]
        == subject
    )
    require(outcome["storeState"] == primary_final["storeState"])
    satisfaction = outcome["outcome"]["state"].lower()
    require(rows[_DONE]["exit"] == (0 if satisfaction == "satisfied" else 1))
    attempted = {True: "yes", False: "no", None: "unknown"}[
        outcome["mutationAttempted"]
    ]

    def frame(phase: str, **fields: object) -> dict:
        return {"phase": phase, "run": run_number, "bound": bound, **fields}

    def component(phase: str, delivery: str, *, final: bool = False) -> dict:
        available = delivery == "present"
        return {
            **frame(phase, bound=initial_bound if phase == "unpriv" else bound),
            "run": 1,
            "pre": _component_state(pre),
            "cmds": cmds if available else [],
            "refresh": _component_state(refresh) if available else "",
            "delivery": delivery,
            "finalObs": _component_state(final_obs) if final else "",
        }

    composition = []
    single_port = []
    for row in boundaries:
        key = (row["job"], row["action"])
        if key == ("observe", "observe-github-anchor"):
            composition.append(
                frame(
                    "unpriv",
                    bound=initial_bound,
                    pre=pre,
                    anchorPre=anchor_pre,
                    anchorMissing=_missing(anchor_initial, anchor_pre),
                )
            )
            single_port.append(component("unpriv", "not-required"))
        elif key == _PRIMARY:
            composition.append(
                frame("isolated-pub-primary", bound=initial_bound)
            )
        elif key == _GATE:
            composition.append(
                frame(
                    "anchor-gate",
                    cmds=cmds,
                    refresh=refresh,
                    refreshMissing=["op1"] if refresh == "missing" else [],
                )
            )
        elif key == _ANCHOR:
            composition.append(
                frame("isolated-pub-anchor", gateDelivery=gate_delivery)
            )
        elif key == ("verify", "observe-browser-store"):
            composition.append(
                frame(
                    "verify",
                    anchorCmds=anchor_cmds,
                    anchorRefresh=anchor_refresh,
                    anchorRefreshMissing=_missing(
                        anchor_publication["before"], anchor_refresh
                    )
                    if anchor_publication is not None
                    else [],
                )
            )
            single_port.append(component("verify", primary_delivery))
        elif key == _DONE:
            composition.append(
                frame(
                    "done",
                    delivery=primary_delivery,
                    anchorDelivery=anchor_delivery,
                    finalObs=final_obs,
                    anchorFinal=anchor_final_obs,
                    anchorFinalMissing=_missing(anchor_final, anchor_final_obs),
                    satisfaction=satisfaction,
                    attempted=attempted,
                )
            )
            single_port.append(component("done", primary_delivery, final=True))

    return (
        composition,
        single_port,
        {
            "subject": subject,
            "target": target,
            "primary": primary_file,
            "anchor": anchor,
            "tag": tag,
        },
    )


def _single(files: list) -> dict:
    if (
        not isinstance(files, list)
        or len(files) != 1
        or not isinstance(files[0], dict)
    ):
        msg = "the controlled capture requires one file per destination"
        raise IncompleteEvidence(msg)
    return files[0]


def _checks(envelope: dict, required: list, status: str) -> bool:
    return envelope["requiredChecks"] == required and envelope["checks"] == [
        {"id": name, "status": status} for name in required
    ]


def _missing(observation: dict, state: str) -> list:
    return (["op0"] if observation["container"] == "Missing" else []) + (
        ["op1"] if state == "missing" else []
    )


def _delivery(envelope: dict | None, *, received: bool) -> str:
    return (
        "present"
        if received
        else "lost"
        if envelope is not None
        else "not-required"
    )


def _component_state(state: str) -> str:
    return "store-accepted" if state == "version-received" else state
