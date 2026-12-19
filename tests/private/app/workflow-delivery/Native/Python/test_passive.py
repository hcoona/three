"""Passive adapter boundaries with controlled native property/config results."""

from __future__ import annotations

import importlib.util
import json
import sys
import tomllib
import warnings
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, PropertyMock

import pytest
from packaging.requirements import InvalidRequirement

ROOT = Path(__file__).resolve().parents[6]
SPEC = importlib.util.spec_from_file_location(
    "workflow_delivery_python_passive",
    ROOT / "src/private/app/workflow-delivery/Native/Python/passive.py",
)
assert SPEC is not None
assert SPEC.loader is not None
passive = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(passive)

MANIFEST = """[project]
name = "example"
version = "1.0"
[build-system]
requires = ["hatchling", "nbgv-python"]
build-backend = "hatchling.build"
"""


@pytest.fixture
def project(tmp_path):
    """Prepare a physical project; native extraction remains substituted."""
    directory = tmp_path / "project with spaces"
    directory.mkdir()
    (directory / "pyproject.toml").write_text(MANIFEST)
    return directory


@pytest.fixture
def builder(monkeypatch):
    """Expose only the native property, so backend-hook calls fail the test."""
    factory = Mock(return_value=SimpleNamespace(build_system_requires=set()))
    monkeypatch.setitem(
        sys.modules, "build", SimpleNamespace(ProjectBuilder=factory)
    )
    return factory


def test_declared_requirements_are_parsed_by_pypa(project, builder):
    """PyPA supplies canonical names and extras; markers are not evaluated."""
    requirements = {
        "nbgv_Python[Mixed.Extra]>=2 ; python_version >= '3.14'",
        "Hatchling >= 1.25",
    }
    builder.return_value.build_system_requires = requirements
    (project / "pyproject.toml").write_text(
        MANIFEST
        + '[tool.uv]\nexclude-newer = "3 days"\n'
        + '[tool.uv.workspace]\nmembers = ["packages/*"]\n'
        + "[tool.uv.sources]\nnbgv-python = { workspace = true }\n"
    )
    before = (project / "pyproject.toml").read_bytes()

    result = passive.inspect_project(project)

    assert result == {
        "directory": str(project.resolve()),
        "build_requirements": [
            {"name": "hatchling", "extras": []},
            {"name": "nbgv-python", "extras": ["mixed-extra"]},
        ],
        "sources": {"nbgv-python": "workspace"},
        "nbgv": None,
    }
    builder.assert_called_once_with(project.resolve())
    assert (project / "pyproject.toml").read_bytes() == before


@pytest.mark.parametrize("manifest", ["", '[project]\nname = "root"\n'])
def test_tableless_context_does_not_inject_a_backend(
    project, builder, manifest
):
    """Root and nonpackage quality contexts do not synthesize default builds."""
    (project / "pyproject.toml").write_text(manifest)

    result = passive.inspect_project(project)

    assert result["build_requirements"] is None
    assert result["nbgv"] is None
    builder.assert_not_called()


@pytest.mark.parametrize(
    "manifest",
    [
        MANIFEST.replace('name = "example"\n', ""),
        MANIFEST.replace('name = "example"', "name = 42"),
        MANIFEST.replace('name = "example"', 'name = "  "'),
        'project = false\n[build-system]\nbuild-backend = "hatchling.build"\n',
        'build-system = false\n[project]\nname = "example"\n',
        MANIFEST.replace('build-backend = "hatchling.build"\n', ""),
        MANIFEST.replace("hatchling.build", "setuptools.build_meta"),
        MANIFEST + 'backend-path = ["."]\n',
        MANIFEST + "[tool.uv]\npackage = false\n",
        MANIFEST + '[tool.uv]\nindex-url = "https://example.invalid"\n',
        MANIFEST + "[tool.uv]\nexclude-newer = true\n",
        MANIFEST + '[tool.uv]\nrequired-environments = "linux"\n',
        MANIFEST + "[tool.uv]\nrequired-environments = []\n",
        MANIFEST + '[tool.uv]\nrequired-environments = ["valid", false]\n',
        MANIFEST + '[tool.uv]\nrequired-environments = ["  "]\n',
        MANIFEST + '[tool.uv]\nexclude-newer = "   "\n',
        MANIFEST + '[tool.uv.exclude-newer-package]\nruff = "1 day"\n',
    ],
)
def test_unsupported_context_fails_before_native_extraction(
    project, builder, manifest
):
    """Request guards act before the fallback-capable native boundary."""
    (project / "pyproject.toml").write_text(manifest)

    with pytest.raises(
        passive.UnsupportedContextError,
        match=r"supported|native adaptation|non-empty string",
    ):
        passive.inspect_project(project)

    builder.assert_not_called()


def test_workspace_required_environment_is_a_configuration_input(builder):
    """Both planning passes accept the actual workspace resolution policy."""
    manifest = ROOT / "pyproject.toml"
    uv = tomllib.loads(manifest.read_text(encoding="utf-8"))["tool"]["uv"]
    assert (
        "sys_platform == 'linux' and platform_machine == 'x86_64'"
        in uv["required-environments"]
    )

    assert passive.inspect_configuration([ROOT]) == {
        "configuration_inputs": [str(manifest)]
    }
    assert passive.inspect_project(ROOT)["build_requirements"] is None
    builder.assert_not_called()


def test_other_version_source_does_not_invoke_nbgv(project, builder):
    """Only native NBGV configuration needs plugin coordinate extraction."""
    (project / "pyproject.toml").write_text(
        MANIFEST + '[tool.hatch.version]\nsource = "code"\n'
    )

    result = passive.inspect_project(project)

    assert result["nbgv"] is None
    assert result["build_requirements"] == []
    builder.assert_called_once_with(project.resolve())


@pytest.mark.parametrize("writes_file", [False, True])
def test_native_plugin_coordinates_are_retained_without_generation(
    project, builder, monkeypatch, writes_file
):
    """Transport native coordinates, including absent generated outputs."""
    manifest = (
        MANIFEST
        + """[tool.hatch.version]
source = "nbgv"
[tool.hatch.version.nbgv]
working-directory = "../shared"
"""
        + (
            """[tool.hatch.build.hooks.nbgv]
file = "generated/version.py"
template = "__version__ = '{version}'"
"""
            if writes_file
            else ""
        )
    )
    (project / "pyproject.toml").write_text(manifest)
    generated = project / "generated/version.py"
    working = project / "../shared"
    config = SimpleNamespace(working_directory=working)
    hook_parser = Mock(
        return_value=SimpleNamespace(file=generated) if writes_file else None
    )
    factory = Mock(return_value=config)
    monkeypatch.setitem(sys.modules, "nbgv_python", SimpleNamespace())
    monkeypatch.setitem(
        sys.modules,
        "nbgv_python.config",
        SimpleNamespace(
            PluginConfig=SimpleNamespace(from_mapping=factory),
            parse_build_hook=hook_parser,
        ),
    )

    result = passive.inspect_project(project)

    assert result["nbgv"] == {
        "working_directory": str(working),
        "generated_file": str(generated) if writes_file else None,
    }
    assert result["build_requirements"] == []
    builder.assert_called_once_with(project.resolve())
    factory.assert_called_once_with(
        project.resolve(),
        {"working-directory": "../shared"},
    )
    hook_parser.assert_called_once_with(
        project.resolve(),
        {
            "hooks": {
                "nbgv": {
                    "file": "generated/version.py",
                    "template": "__version__ = '{version}'",
                }
            }
        }
        if writes_file
        else {},
    )
    assert not generated.exists()
    assert (project / "pyproject.toml").read_text() == manifest


def test_previous_endpoint_uses_its_legacy_writer(
    project, builder, monkeypatch
):
    """The candidate reader also queries the previous endpoint's plugin."""
    manifest = (
        MANIFEST
        + """[tool.hatch.version]
source = "nbgv"
[tool.hatch.version.nbgv.write]
file = "generated/version.py"
"""
    )
    (project / "pyproject.toml").write_text(manifest)
    generated = project / "generated/version.py"
    factory = Mock(
        return_value=SimpleNamespace(
            working_directory=project, write=SimpleNamespace(file=generated)
        )
    )
    monkeypatch.setitem(sys.modules, "nbgv_python", SimpleNamespace())
    monkeypatch.setitem(
        sys.modules,
        "nbgv_python.config",
        SimpleNamespace(PluginConfig=SimpleNamespace(from_mapping=factory)),
    )

    result = passive.inspect_project(project)

    assert result["nbgv"] == {
        "working_directory": str(project),
        "generated_file": str(generated),
    }
    factory.assert_called_once_with(
        project.resolve(), {"write": {"file": "generated/version.py"}}
    )
    builder.assert_called_once_with(project.resolve())
    assert not generated.exists()


@pytest.mark.parametrize("failure_phase", ["constructor", "property", "plugin"])
def test_native_failure_is_terminal_and_cli_is_sanitized(
    project, builder, monkeypatch, capsys, failure_phase
):
    """A failed native read yields no partial facts or raw diagnostics."""
    failure = RuntimeError("private-source-token")
    if failure_phase == "constructor":
        builder.side_effect = failure
    elif failure_phase == "property":
        instance = Mock(spec=["build_system_requires"])
        monkeypatch.setattr(
            type(instance),
            "build_system_requires",
            PropertyMock(side_effect=failure),
            raising=False,
        )
        builder.return_value = instance
    else:
        (project / "pyproject.toml").write_text(
            MANIFEST + '[tool.hatch.version]\nsource = "nbgv"\n'
        )
        monkeypatch.setitem(sys.modules, "nbgv_python", SimpleNamespace())
        monkeypatch.setitem(
            sys.modules,
            "nbgv_python.config",
            SimpleNamespace(
                PluginConfig=SimpleNamespace(
                    from_mapping=Mock(side_effect=failure)
                ),
                parse_build_hook=Mock(),
            ),
        )
    monkeypatch.setattr(sys, "argv", ["passive", str(project)])

    assert passive.main() == 1

    result = capsys.readouterr()
    assert result.out == ""
    assert result.err == "Passive extraction failed (RuntimeError).\n"
    assert "private-source-token" not in result.err
    builder.assert_called_once_with(project.resolve())


@pytest.mark.parametrize(
    ("manifest", "exception_class"),
    [
        ("[invalid", tomllib.TOMLDecodeError),
        ("tool = false\n", passive.UnsupportedContextError),
        ("[tool]\nuv = false\n", passive.UnsupportedContextError),
    ],
)
def test_malformed_structure_cannot_reach_native_extraction(
    project, builder, manifest, exception_class
):
    """Syntax and physical table failures remain terminal."""
    (project / "pyproject.toml").write_text(manifest)

    with pytest.raises(exception_class):
        passive.inspect_project(project)

    builder.assert_not_called()


def test_cli_emits_one_complete_response(project, builder, monkeypatch, capsys):
    """The command transfers only successfully extracted facts."""
    builder.return_value.build_system_requires = {"hatchling", "nbgv-python"}
    monkeypatch.setattr(sys, "argv", ["passive", str(project)])

    assert passive.main() == 0

    result = capsys.readouterr()
    assert json.loads(result.out) == {
        "directory": str(project.resolve()),
        "build_requirements": [
            {"name": "hatchling", "extras": []},
            {"name": "nbgv-python", "extras": []},
        ],
        "sources": {},
        "nbgv": None,
    }
    assert result.err == ""


def test_cli_explains_unsupported_context(
    project, builder, monkeypatch, capsys
):
    """Application request guards identify the unsupported shape safely."""
    (project / "pyproject.toml").write_text(
        MANIFEST + '[tool.uv]\nindex-url = "private-source-token"\n'
    )
    monkeypatch.setattr(sys, "argv", ["passive", str(project)])

    assert passive.main() == 1

    result = capsys.readouterr()
    assert result.out == ""
    assert result.err == (
        "Unsupported Python context: "
        "The requested UV settings need native adaptation.\n"
    )
    builder.assert_not_called()


def test_configuration_preflight_reads_ancestors_without_native_extraction(
    project, builder, monkeypatch, capsys
):
    """Config-only preflight never enters unrelated build or plugin code."""
    ancestor = project.parent
    manifest = MANIFEST.replace("hatchling.build", "unrelated_backend")
    (ancestor / "pyproject.toml").write_text(
        manifest + '[tool.hatch.version]\nsource = "nbgv"\n'
    )
    plugin = Mock(side_effect=AssertionError("No plugin extraction allowed"))
    monkeypatch.setitem(sys.modules, "nbgv_python", SimpleNamespace())
    monkeypatch.setitem(
        sys.modules,
        "nbgv_python.config",
        SimpleNamespace(PluginConfig=SimpleNamespace(from_mapping=plugin)),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["passive", "--configuration-only", str(project), str(ancestor)],
    )

    assert passive.main() == 0

    result = capsys.readouterr()
    assert json.loads(result.out) == {
        "configuration_inputs": [
            str(project.resolve() / "pyproject.toml"),
            str(ancestor.resolve() / "pyproject.toml"),
        ]
    }
    assert result.err == ""
    builder.assert_not_called()
    plugin.assert_not_called()


@pytest.mark.parametrize(
    "case",
    [
        (
            '[tool.uv]\noffline = "private-setting"\n',
            (
                "Unsupported Python context: "
                "The requested UV settings need native adaptation.\n"
            ),
        ),
        (
            "[private-malformed",
            "Passive extraction failed (TOMLDecodeError).\n",
        ),
        (
            "tool = false\n",
            "Unsupported Python context: The tool table must be a table.\n",
        ),
    ],
)
def test_configuration_preflight_rejects_ancestor_settings(
    project, builder, monkeypatch, capsys, case
):
    """A later invalid context yields no partial input list or native calls."""
    ancestor = project.parent
    manifest, diagnostic = case
    (ancestor / "pyproject.toml").write_text(manifest)
    monkeypatch.setattr(
        sys,
        "argv",
        ["passive", "--configuration-only", str(project), str(ancestor)],
    )

    assert passive.main() == 1

    result = capsys.readouterr()
    assert result.out == ""
    assert result.err == diagnostic
    assert "private-" not in result.err
    builder.assert_not_called()


@pytest.mark.parametrize("fails", [False, True])
def test_native_warnings_preserve_cli_outcome_and_do_not_escape(
    project, builder, monkeypatch, capsys, fails
):
    """Contain warning payloads and preserve native outcomes."""
    native_result = builder.return_value

    def native_constructor(_directory):
        warnings.warn("private-source-warning", UserWarning, stacklevel=1)
        if fails:
            message = "private-native-error"
            raise RuntimeError(message)
        return native_result

    builder.side_effect = native_constructor
    monkeypatch.setattr(sys, "argv", ["passive", str(project)])

    with warnings.catch_warnings(record=True) as outside:
        warnings.simplefilter("always")
        assert passive.main() == int(fails)
        warnings.warn("outside-extraction", UserWarning, stacklevel=1)

    assert [str(warning.message) for warning in outside] == [
        "outside-extraction"
    ]
    result = capsys.readouterr()
    if fails:
        assert result.out == ""
        assert result.err == "Passive extraction failed (RuntimeError).\n"
    else:
        assert json.loads(result.out) == {
            "directory": str(project.resolve()),
            "build_requirements": [],
            "sources": {},
            "nbgv": None,
        }
        assert result.err == ""
    assert "private-source-warning" not in result.out + result.err
    assert "private-native-error" not in result.out + result.err
    builder.assert_called_once_with(project.resolve())


@pytest.mark.parametrize(
    ("source", "kind"),
    [
        ("{ workspace = true }", "workspace"),
        ("{ workspace = false }", "unsupported"),
        ('{ path = "../plugin" }', "unsupported"),
        ('{ git = "https://example.invalid/plugin.git" }', "unsupported"),
        ('{ index = "private" }', "unsupported"),
        ("{ workspace = true, editable = false }", "unsupported"),
        (
            "[{ workspace = true, marker = \"sys_platform == 'linux'\" }]",
            "unsupported",
        ),
    ],
)
@pytest.mark.usefixtures("builder")
def test_sources_are_classified_without_lowering(project, source, kind):
    """Admit only an exact workspace reference; keep other shapes visible."""
    (project / "pyproject.toml").write_text(
        MANIFEST + f"[tool.uv.sources]\nNBGV_Python = {source}\n"
    )

    assert passive.inspect_project(project)["sources"] == {"nbgv-python": kind}


@pytest.mark.parametrize(
    "requirement",
    [
        "nbgv-python @ https://example.invalid/plugin.whl",
        "nbgv-python @ file:///unowned/plugin",
    ],
)
def test_direct_url_build_requirements_are_unsupported(
    project, builder, requirement
):
    """URL requirements bypass the workspace join and remain unsupported."""
    builder.return_value.build_system_requires = {"hatchling", requirement}

    with pytest.raises(passive.UnsupportedContextError, match="URL"):
        passive.inspect_project(project)


def test_malformed_build_requirement_is_terminal(project, builder):
    """A requirement PyPA cannot parse yields no partial facts."""
    builder.return_value.build_system_requires = {"hatchling", "nbgv-python["}

    with pytest.raises(InvalidRequirement):
        passive.inspect_project(project)


@pytest.mark.usefixtures("builder")
def test_sources_must_be_a_table(project):
    """A malformed source table cannot be admitted."""
    (project / "pyproject.toml").write_text(
        MANIFEST + "[tool.uv]\nsources = 1\n"
    )

    with pytest.raises(passive.UnsupportedContextError, match="sources"):
        passive.inspect_project(project)
