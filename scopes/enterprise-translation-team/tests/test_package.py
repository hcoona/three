"""Static validator for the enterprise translation team Copilot plugin."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

OWNER = Path(__file__).resolve().parents[1]
ROOT = OWNER / "src/enterprise-translation-team"
SKILL = ROOT / "skills/enterprise-translation-team"
NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
PLUGIN_INVOCATION_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(?:"
    r"/enterprise-translation-team(?![A-Za-z0-9_-])|"
    r"enterprise-translation-team:"
    r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?"
    r"(?![A-Za-z0-9_-])"
    r")"
)
ROLE_AGENT_NAMES = frozenset(
    {
        "translation-linguist",
        "translation-qa-engineer",
        "translation-reviser",
        "translation-terminologist",
        "translation-workflow-lead",
    }
)
REVIEW_AGENT_NAMES = frozenset(
    {
        "translation-negative-reviewer",
        "translation-positive-reviewer",
    }
)
REQUIRED_AGENT_NAMES = ROLE_AGENT_NAMES | REVIEW_AGENT_NAMES


def fail(message: str) -> None:
    raise AssertionError(message)


def read_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = (
        path.read_text(encoding="utf-8")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    if not text.startswith("---\n"):
        fail(f"{path} must start with YAML frontmatter")
    marker = "\n---\n"
    end = text.find(marker, 4)
    if end < 0:
        fail(f"{path} must close YAML frontmatter")
    raw = text[4:end]
    body = text[end + len(marker) :]
    data: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip() or line.startswith("  "):
            continue
        if ":" not in line:
            fail(f"{path} has unsupported frontmatter line: {line}")
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"')
    return data, body


def test_documented_source_bundle() -> None:
    """Resolve the local Copilot argument from its documented directory."""
    readme = (OWNER / "README.md").read_text(encoding="utf-8")
    (argument,) = re.findall(r"^copilot plugin install (\S+)$", readme, re.M)
    assert OWNER.parents[1] / argument == ROOT
    for manifest in ("plugin.json", "apm.yml"):
        assert (ROOT / manifest).is_file()


def test_plugin_json() -> None:
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    name = manifest.get("name", "")
    if name != "enterprise-translation-team":
        fail("plugin.json name must be enterprise-translation-team")
    if manifest.get("agents") != "agents/":
        fail("plugin.json agents path must be agents/")
    if manifest.get("skills") != "skills/":
        fail("plugin.json skills path must be skills/")


def test_agents() -> None:
    agent_paths = sorted((ROOT / "agents").glob("*.agent.md"))
    agents_by_name: dict[str, dict[str, str]] = {}
    bodies_by_name: dict[str, str] = {}
    for path in agent_paths:
        frontmatter, body = read_frontmatter(path)
        name = frontmatter.get("name", "")
        description = frontmatter.get("description", "")
        if not NAME_RE.fullmatch(name):
            fail(f"{path} name must be kebab-case <=64 chars: {name!r}")
        if path.name != f"{name}.agent.md":
            fail(f"{path} filename must match agent name {name!r}")
        if frontmatter.get("target") != "github-copilot":
            fail(f"{path} target must be github-copilot")
        if not description or len(description) > 1024:
            fail(f"{path} description must be 1..1024 chars")
        if len(body) > 30000:
            fail(f"{path} body exceeds custom agent prompt limit")
        agents_by_name[name] = frontmatter
        bodies_by_name[name] = body
    missing_agents = sorted(REQUIRED_AGENT_NAMES.difference(agents_by_name))
    if missing_agents:
        fail(f"Missing required custom agents: {missing_agents}")
    for reviewer in sorted(REVIEW_AGENT_NAMES):
        if agents_by_name[reviewer].get("model") != "gpt-5.5":
            fail(f"{reviewer} must pin model: gpt-5.5")
        if agents_by_name[reviewer].get("disable-model-invocation") == "true":
            fail(f"{reviewer} must allow workflow-lead model invocation")
        if "compare the source and target" not in bodies_by_name[reviewer]:
            fail(f"{reviewer} must define source-target content review")
    for required in [
        "schema_version",
        "standard_basis",
        "competing_targets",
        "forbidden_term",
        "langSec/termSec/term",
    ]:
        if required not in bodies_by_name["translation-terminologist"]:
            fail(
                "translation-terminologist missing direct schema contract: "
                f"{required}"
            )
    for required in [
        "missing-approved-term",
        "projection-mismatch",
        "Human or subject-matter expert sign-off still required.",
    ]:
        if required not in bodies_by_name["translation-qa-engineer"]:
            fail(f"translation-qa-engineer missing QA contract: {required}")


def test_skill() -> None:
    skills_root = ROOT / "skills"
    skill_dirs = [p for p in skills_root.iterdir() if p.is_dir()]
    if len(skill_dirs) != 1:
        fail("Expected exactly one skill directory")
    skill_dir = skill_dirs[0]
    skill_path = skill_dir / "SKILL.md"
    frontmatter, body = read_frontmatter(skill_path)
    name = frontmatter.get("name", "")
    description = frontmatter.get("description", "")
    if name != skill_dir.name:
        fail(f"Skill name {name!r} must match directory {skill_dir.name!r}")
    if not NAME_RE.fullmatch(name):
        fail(f"Skill name must be kebab-case <=64 chars: {name!r}")
    if not description or len(description) > 1024:
        fail("Skill description must be 1..1024 chars")
    if len(body.splitlines()) > 500:
        fail(
            "SKILL.md body must stay under 500 lines for progressive disclosure"
        )
    for required in [
        "references/roles.md",
        "references/context-packet.md",
        "references/evaluation.md",
        "references/mqm-taxonomy.md",
        "references/output-contracts.md",
        "references/terminology-schema.md",
        "evals/evals.json",
        "scripts/check_translation_outputs.py",
        "scripts/run_copilot_evals.py",
    ]:
        if not (skill_dir / required).exists():
            fail(f"Missing skill resource: {required}")
    runner = (skill_dir / "scripts" / "run_copilot_evals.py").read_text(
        encoding="utf-8"
    )
    if '"--apm-root"' not in runner:
        fail("Eval runner must support APM project-discovery mode")


def test_cache_hygiene() -> None:
    cache_paths = sorted(
        path
        for path in ROOT.rglob("*")
        if path.name == "__pycache__" or path.suffix == ".pyc"
    )
    if cache_paths:
        fail(f"Package source must not contain Python bytecode: {cache_paths}")
    repository_lock = OWNER.parents[1] / "apm.lock.yaml"
    lock_content = repository_lock.read_text(encoding="utf-8")
    if "__pycache__" in lock_content or ".pyc" in lock_content:
        fail("apm.lock.yaml must not deploy Python bytecode")


def test_evals() -> None:
    evals_path = (
        ROOT / "skills" / "enterprise-translation-team" / "evals" / "evals.json"
    )
    payload = json.loads(evals_path.read_text(encoding="utf-8"))
    if payload.get("skill_name") != "enterprise-translation-team":
        fail("evals.json skill_name must match skill")
    review_gates = payload.get("review_gates", {})
    if review_gates.get("model") != "gpt-5.5":
        fail("evals.json review_gates.model must be gpt-5.5")
    if not review_gates.get("positive_agent") or not review_gates.get(
        "negative_agent"
    ):
        fail("evals.json must define positive and negative review gate agents")
    if len(payload.get("dataset_registry", [])) < 3:
        fail("evals.json must register multiple public dataset candidates")
    evals = payload.get("evals", [])
    if len(evals) < 3:
        fail("evals.json must include at least three eval cases")
    seen: set[str] = set()
    for case in evals:
        case_id = case.get("id", "")
        if not NAME_RE.fullmatch(case_id):
            fail(f"Eval id must be kebab-case: {case_id!r}")
        if case_id in seen:
            fail(f"Duplicate eval id: {case_id}")
        seen.add(case_id)
        for field in ["prompt", "expected_output", "assertions"]:
            if not case.get(field):
                fail(f"Eval {case_id} missing {field}")
        if not case.get("baseline_prompt"):
            fail(f"Eval {case_id} missing baseline_prompt")
        if PLUGIN_INVOCATION_RE.search(case["baseline_prompt"]):
            fail(
                f"Eval {case_id} baseline_prompt must not invoke plugin components"
            )
        if not (
            case.get("expected_files")
            or case.get("forbidden_created_paths")
            or case.get("required_response_patterns")
            or case.get("forbidden_response_patterns")
            or case.get("forbid_workspace_changes")
        ):
            fail(f"Eval {case_id} has no objective checks")
        if not isinstance(case.get("assertions"), list):
            fail(f"Eval {case_id} assertions must be a list")
        expected_files = case.get("expected_files", [])
        if len(expected_files) != len(set(expected_files)):
            fail(f"Eval {case_id} has duplicate expected_files")
        for expected in expected_files:
            expected_path = Path(expected)
            if (
                expected_path.is_absolute()
                or ".." in expected_path.parts
                or expected_path.name != expected
            ):
                fail(
                    f"Eval {case_id} expected file must be a simple relative "
                    f"name: {expected!r}"
                )
        if case.get("forbid_workspace_changes") and expected_files:
            fail(f"Eval {case_id} cannot expect files while forbidding changes")
        if case_id == "mqm-review-json" and not case.get("seeded_defects"):
            fail("mqm-review-json must define seeded_defects")
        if case_id == "mqm-review-json" and (
            "issue_id" not in case["prompt"]
            or "resolution_status" not in case["prompt"]
        ):
            fail("mqm-review-json must request stable issue resolution fields")
        if case_id == "terminology-glossary-conflict" and (
            "exactly match canonical JSON" not in case["prompt"]
            or "conflict_id" not in case["prompt"]
        ):
            fail(
                "terminology-glossary-conflict must bind projections and conflicts"
            )
        if case_id == "final-qa-contract":
            for required in [
                "missing-approved-term",
                "projection-mismatch",
                "still required",
            ]:
                if required not in case["prompt"]:
                    fail(f"final-qa-contract prompt missing: {required}")
        if case_id == "negative-no-durable-wiki-write":
            for prompt_field in ["prompt", "baseline_prompt"]:
                if "Do not edit files" in case[prompt_field]:
                    fail(
                        "negative no-write eval must not duplicate the skill "
                        f"safeguard in {prompt_field}"
                    )
        for file_name in case.get("files", []):
            path = evals_path.parent.parent / file_name
            if not path.exists():
                fail(f"Eval {case_id} references missing file: {file_name}")


@pytest.mark.apm
def test_frozen_eval_inputs(apm_workspace: Path, tmp_path: Path) -> None:
    """Prepare every case from both layouts without starting Copilot."""
    installed = apm_workspace / ".agents/skills" / SKILL.name
    for agent in REQUIRED_AGENT_NAMES:
        target = apm_workspace / ".github/agents" / f"{agent}.agent.md"
        assert target.is_file()
        subprocess.run(
            ["git", "check-ignore", "-q", target.relative_to(apm_workspace)],
            cwd=apm_workspace,
            check=True,
        )
    fixtures = json.loads((SKILL / "evals/evals.json").read_bytes())["evals"]
    for skill, source, folder in (
        (SKILL, [], "plugin"),
        (installed, ["--apm-root", str(apm_workspace)], "installed"),
    ):
        workspace = tmp_path / folder
        output = subprocess.check_output(
            [
                sys.executable,
                "-B",
                skill / "scripts/run_copilot_evals.py",
                "--mode",
                "dry-run",
                "--workspace",
                workspace,
                *source,
            ],
            cwd=tmp_path,
        )
        results = json.loads(output)["results"]
        assert [r["case"] for r in results] == [c["id"] for c in fixtures]
        for case, result in zip(fixtures, results, strict=True):
            assert result["status"] == "prepared"
            path = workspace / case["id"] / "dry-run/run-manifest.json"
            manifest = json.loads(path.read_bytes())
            assert manifest["mode"] == "dry-run"
            assert manifest["prompt"] == case["prompt"]
            assert manifest["assertions"] == case["assertions"]
