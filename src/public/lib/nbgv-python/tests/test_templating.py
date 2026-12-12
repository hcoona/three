# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Tests for template field generation."""

from __future__ import annotations

from ast import literal_eval
from json import loads
from runpy import run_path
from typing import TYPE_CHECKING

import pytest
from nbgv_python.templating import (
    TemplateFieldsConfig,
    VersionTupleConfig,
    build_template_fields,
)
from nbgv_python.writer import WriteConfig, write_version_file

if TYPE_CHECKING:
    from pathlib import Path


def test_build_template_fields_default() -> None:
    """Default configuration should expose core fields."""
    info = {
        "SimpleVersion": "1.2.3",
        "VersionMajor": 1,
        "VersionMinor": 2,
        "BuildNumber": 3,
        "PrereleaseVersionNoLeadingHyphen": "",
        "BuildMetadataFragment": "+abc123",
    }
    fields = build_template_fields(
        version="1.2.3",
        normalized_version="1.2.3",
        version_info=info,
    )
    assert fields["version"] == "1.2.3"
    assert fields["normalized_version"] == "1.2.3"
    assert fields["version_tuple"] == "(1, 2, 3)"
    assert fields["SimpleVersion"] == "1.2.3"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1.2.3a1", '(0, 1, 2, 3, "a1")'),
        ("1.2.3.post1", '(0, 1, 2, 3, "post", 1)'),
        ("1!1.2.3", "(1, 1, 2, 3)"),
    ],
)
def test_build_template_fields_pep440(value: str, expected: str) -> None:
    """PEP 440 tuples should include release metadata."""
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(mode="pep440", epoch=True)
    )
    fields = build_template_fields(
        version=value,
        normalized_version=value,
        version_info={},
        config=config,
    )
    assert fields["version_tuple"] == expected


def test_build_template_fields_pep440_epoch_default_absent() -> None:
    """PEP 440 tuple omits epoch when not configured and value lacks one."""
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(mode="pep440", epoch=None)
    )
    fields = build_template_fields(
        version="1.2.3",
        normalized_version="1.2.3",
        version_info={},
        config=config,
    )
    assert fields["version_tuple"] == "(1, 2, 3)"


def test_build_template_fields_nbgv_custom_fields() -> None:
    """Custom field lists should project NBGV metadata in order."""
    info = {
        "SemVer2": "1.2.3-beta.1+abc",
        "PrereleaseVersionNoLeadingHyphen": "beta.1",
        "VersionMajor": 1,
        "VersionMinor": 2,
        "BuildNumber": 99,
    }
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(
            mode="nbgv",
            fields=(
                "VersionMajor",
                "VersionMinor",
                "BuildNumber",
                "PrereleaseVersionNoLeadingHyphen",
            ),
        )
    )
    fields = build_template_fields(
        version="1.2.3-beta.1",
        normalized_version="1.2.3b1",
        version_info=info,
        config=config,
    )
    assert fields["version_tuple"] == '(1, 2, 99, "beta.1")'


def test_build_template_fields_nbgv_normalized_prerelease() -> None:
    """Normalized prerelease option should collapse beta.1 -> b1."""
    info = {
        "SemVer2": "1.2.3-beta.1+abc",
        "PrereleaseVersionNoLeadingHyphen": "beta.1",
        "VersionMajor": 1,
        "VersionMinor": 2,
        "BuildNumber": 99,
    }
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(
            mode="nbgv",
            fields=(
                "VersionMajor",
                "VersionMinor",
                "BuildNumber",
                "PrereleaseVersionNoLeadingHyphen",
            ),
            normalized_prerelease=True,
        )
    )
    fields = build_template_fields(
        version="1.2.3-beta.1",
        normalized_version="1.2.3b1",
        version_info=info,
        config=config,
    )
    assert fields["version_tuple"] == '(1, 2, 99, "b1")'


def test_build_template_fields_pep440_epoch_forced() -> None:
    """PEP 440 tuple includes epoch when forced even if zero."""
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(mode="pep440", epoch=True)
    )
    fields = build_template_fields(
        version="1.2.3",
        normalized_version="1.2.3",
        version_info={},
        config=config,
    )
    assert fields["version_tuple"].startswith("(0, 1, 2, 3")


def test_build_template_fields_single_element_tuple() -> None:
    """Single element tuples should include a trailing comma."""
    info = {"VersionMajor": 1}
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(mode="nbgv", fields=("VersionMajor",))
    )
    fields = build_template_fields(
        version="1.0.0",
        normalized_version="1.0.0",
        version_info=info,
        config=config,
    )
    assert fields["version_tuple"] == "(1,)"


def test_build_template_fields_nbgv_boolean_component() -> None:
    """Boolean metadata should render as Python boolean literals."""
    info = {
        "VersionMajor": True,
    }
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(mode="nbgv", fields=("VersionMajor",))
    )
    fields = build_template_fields(
        version="1.0.0",
        normalized_version="1.0.0",
        version_info=info,
        config=config,
    )
    assert fields["version_tuple"] == "(True,)"


def test_build_template_fields_nbgv_boolean_component_false() -> None:
    """False should render as the unquoted literal 'False'."""
    info = {
        "VersionMajor": False,
    }
    config = TemplateFieldsConfig(
        version_tuple=VersionTupleConfig(mode="nbgv", fields=("VersionMajor",))
    )
    fields = build_template_fields(
        version="1.0.0",
        normalized_version="1.0.0",
        version_info=info,
        config=config,
    )
    assert fields["version_tuple"] == "(False,)"


@pytest.mark.parametrize("double_quote", [True, False])
def test_generated_tuple_preserves_nested_literal_types(
    *, double_quote: bool, tmp_path: Path
) -> None:
    """Read the generated module as a consumer would."""
    info = {
        "GitCommitIdShort": "0481029",
        "BuildNumber": 3,
        "PublicRelease": False,
        "Extra": {"first": ["'\"\\\t\n\x00漢", None, True, 0.5], "empty": ""},
    }
    path = tmp_path / "_version.py"
    fields = build_template_fields(
        version="1.2.3",
        version_info=info,
        config=TemplateFieldsConfig(
            VersionTupleConfig(fields=tuple(info), double_quote=double_quote)
        ),
    )
    write_version_file(WriteConfig(path, "VALUE = {version_tuple}"), fields)
    value = run_path(str(path))["VALUE"]
    assert value == tuple(info.values())
    assert tuple(map(type, value)) == (str, int, bool, dict)
    assert tuple(map(type, value[-1]["first"])) == (
        str,
        type(None),
        bool,
        float,
    )
    assert fields["version_tuple"][1] == ('"' if double_quote else "'")


@pytest.mark.parametrize(
    ("source", "normalize", "expected"),
    [
        ("", True, ()),
        ("beta.1", True, ("b1",)),
        ("dev.2", True, ("dev2",)),
        ("beta.1.dev.2", False, ("beta.1.dev.2",)),
    ],
)
def test_normalized_prerelease_is_independent_of_package(
    *, source: str, normalize: bool, expected: tuple[str, ...]
) -> None:
    """Use the source even with independently supplied Python input."""
    fields = build_template_fields(
        version="raw",
        normalized_version="1.2.3rc1",
        version_info={"PrereleaseVersionNoLeadingHyphen": source},
        config=TemplateFieldsConfig(
            VersionTupleConfig(
                fields=("prerelease_version_no_leading_hyphen",),
                normalized_prerelease=normalize,
            )
        ),
    )
    assert literal_eval(fields["version_tuple"]) == expected


@pytest.mark.parametrize("epoch", [None, True, False])
def test_pep440_tuple_retains_release_zeros_and_canonical_segments(
    *,
    epoch: bool | None,
) -> None:
    """Round-trip Python components independently of the raw selector."""
    fields = build_template_fields(
        version="raw",
        normalized_version="2!1.2.0b1.post1.dev0+LOCAL.007",
        version_info={},
        config=TemplateFieldsConfig(
            VersionTupleConfig(mode="pep440", epoch=epoch)
        ),
    )
    assert fields["normalized_version"] == "2!1.2.0b1.post1.dev0+local.7"
    assert literal_eval(fields["version_tuple"]) == (
        (() if epoch is False else (2,))
        + (1, 2, 0, "b1", "post", 1, "dev", 0, "+", "local.7")
    )


@pytest.mark.parametrize("value", ["beta.1.dev.2", float("inf"), True])
def test_nbgv_tuple_rejects_unsupported_normalization(value: object) -> None:
    """Report the field that cannot be rendered."""
    field = "PrereleaseVersionNoLeadingHyphen"
    with pytest.raises(RuntimeError, match=field):
        build_template_fields(
            version="1.2.3",
            version_info={field: value},
            config=TemplateFieldsConfig(
                VersionTupleConfig(fields=(field,), normalized_prerelease=True)
            ),
        )


def test_tuple_rejects_nonfinite_nested_number() -> None:
    """Reject values without a self-contained Python literal."""
    with pytest.raises(RuntimeError, match="finite numbers"):
        build_template_fields(
            version="1.2.3",
            version_info={"Extra": [float("nan")]},
            config=TemplateFieldsConfig(VersionTupleConfig(fields=("Extra",))),
        )


def test_standalone_binds_aliases_without_overwriting_selection() -> None:
    """Give both field forms to standalone consumers of the raw API."""
    info = {"Version": "1.2.3.4", "GitCommitId": "0481029"}
    fields = build_template_fields(
        version="1.2.3-beta.1",
        version_info=info,
        config=TemplateFieldsConfig(VersionTupleConfig(fields=("version",))),
    )
    assert fields["GitCommitId"] == fields["git_commit_id"] == "0481029"
    assert fields["Version"] == "1.2.3.4"
    assert fields["version"] == "1.2.3-beta.1"
    assert fields["version_tuple"] == '("1.2.3.4",)'
    assert info == {"Version": "1.2.3.4", "GitCommitId": "0481029"}


def test_tuple_rejects_json_beyond_python_literal_nesting() -> None:
    """Fail with field context before emitting an unimportable expression."""
    depth = 250
    nested = loads("[" * depth + "0" + "]" * depth)
    with pytest.raises(
        RuntimeError, match="Cannot render version tuple field 'Extra'"
    ):
        build_template_fields(
            version="1.2.3",
            version_info={"Extra": nested},
            config=TemplateFieldsConfig(VersionTupleConfig(fields=("Extra",))),
        )
