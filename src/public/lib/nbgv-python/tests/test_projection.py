# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Check the strict projection through the Hatch and string API boundaries."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from nbgv_python.errors import NbgvVersionNormalizationError
from nbgv_python.hatch_plugin import NbgvVersionSource
from nbgv_python.models import GitVersion
from nbgv_python.versioning import normalize_version_field
from packaging.version import Version

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


_BUILD_POSITION = 2


@pytest.fixture
def resolve(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., dict]:
    """Run the Hatch version source with a structured NBGV response."""

    def run(  # noqa: PLR0913
        value="1.2.3",
        *,
        pre="",
        public=True,
        position=3,
        height=7,
        offset=0,
        prefix=None,
        metadata=None,
        overrides=None,
        **settings,
    ):
        payload = {
            "Version": "1.2.3",
            "VersionMajor": 1,
            "VersionMinor": 2,
            "BuildNumber": int(value.split(".")[2].split("-")[0].split("+")[0])
            if position == _BUILD_POSITION
            else 3,
            "SemVer2": value,
            "NpmPackageVersion": value,
            "VersionFileFound": True,
            "PublicRelease": public,
            "GitCommitId": "deadbeef0123456789",
            "GitCommitIdShort": "deadbeef",
            "PrereleaseVersionNoLeadingHyphen": pre,
            "VersionOptions": {
                "Version": {"VersionHeightPosition": position},
                "GitCommitIdPrefix": prefix,
            },
            "VersionHeight": height,
            "VersionHeightOffset": offset,
            "BuildMetadata": metadata if metadata is not None else [],
        }
        payload.update(overrides or {})
        monkeypatch.setattr(
            "nbgv_python.hatch_plugin.NbgvRunner.get_version",
            lambda *_: GitVersion.from_payload(payload),
        )
        plugin = NbgvVersionSource(str(tmp_path), {"nbgv": settings})
        return plugin.get_version_data()

    return run


@pytest.mark.parametrize(
    "field", ["SemVer2", "semver2", "NpmPackageVersion", "npm-package-version"]
)
def test_projection_reaches_all_aliases_and_template(
    resolve: Callable[..., dict], tmp_path: Path, field: str
) -> None:
    """Keep the original and normalized values in the generated file."""
    raw = "1.2.3-preview.2.gbe27895+A.B.C-D"
    data = resolve(
        raw,
        pre="preview.2",
        public=False,
        position=4,
        height=2,
        metadata=["A.B", "C-D"],
        prerelease={"beta": "preview"},
        write={
            "file": "version.txt",
            "template": "{version} {Version} {normalized_version}",
        },
        **{"version-field": field},
    )
    assert data["version"] == "1.2.3b2.dev0+gbe27895.a.b.c.d"
    assert data["metadata"]["GitCommitIdShort"] == "deadbeef"
    assert (tmp_path / "version.txt").read_text() == (
        f"{raw} 1.2.3 {data['version']}\n"
    )


@pytest.mark.parametrize(
    ("raw", "pre", "position", "height", "offset", "expected"),
    [
        ("1.2.7-g0481029", "", 2, 6, 1, "1.2.7.dev0+g0481029"),
        ("1.2.3-beta.7.g0481029", "beta.7", 4, 6, 1, "1.2.3b7.dev0+g0481029"),
        ("1.2.3-g0481029", "", 3, 6, 1, "1.2.3.dev7+g0481029"),
        ("1.2.3-g0481029", "", 3, 0, -1, "1.2.3.dev0+g0481029"),
        ("1.2.3-g0481029", "", None, 0, 0, "1.2.3.dev0+g0481029"),
        (
            "1.2.3-alpha.0.g0481029",
            "alpha.0",
            4,
            1,
            -1,
            "1.2.3a0.dev0+g0481029",
        ),
    ],
)
def test_local_build_sorts_below_promotion(  # noqa: PLR0913, PLR0917
    resolve: Callable[..., dict],
    raw: str,
    pre: str,
    position: int | None,
    height: int,
    offset: int,
    expected: str,
) -> None:
    """Use height once and preserve the emitted version identity."""
    facts = {
        "pre": pre,
        "position": position,
        "height": height,
        "offset": offset,
    }
    version = resolve(raw, public=False, **facts)["version"]
    promoted = resolve(
        raw.removesuffix(".g0481029").removesuffix("-g0481029"), **facts
    )
    assert version == expected
    assert Version(version) < Version(promoted["version"])


def test_hash_digits_do_not_leak_into_revision_order(
    resolve: Callable[..., dict],
) -> None:
    """Use height for ordering and the complete tag for local identity."""
    first = resolve("1.2.3-ufc6527dd99", public=False, prefix="u", height=1)[
        "version"
    ]
    second = resolve("1.2.3-ufcdd652799", public=False, prefix="u", height=1)[
        "version"
    ]
    later = resolve("1.2.3-u0481029", public=False, prefix="u", height=2)[
        "version"
    ]
    assert first == "1.2.3.dev1+ufc6527dd99"
    assert second == "1.2.3.dev1+ufcdd652799"
    assert Version(first) != Version(second)
    assert max(Version(first), Version(second)) < Version(later)


def test_explicit_label_replacement_and_bare_zero(
    resolve: Callable[..., dict],
) -> None:
    """Project preview and reserve zero for the bare phase."""
    settings = {"prerelease": {"beta": "preview", "allow-implicit-zero": True}}
    series = ["dev.99", "alpha", "alpha.1", "preview", "preview.2", "rc.1", ""]
    versions = [
        resolve(f"1.2.3-{pre}" if pre else "1.2.3", pre=pre, **settings)[
            "version"
        ]
        for pre in series
    ]
    assert versions == [
        "1.2.3.dev99",
        "1.2.3a0",
        "1.2.3a1",
        "1.2.3b0",
        "1.2.3b2",
        "1.2.3rc1",
        "1.2.3",
    ]
    assert list(map(Version, versions)) == sorted(map(Version, versions))
    for pre in ["alpha.0", "beta.1", "preview.0", "dev", "ci.1"]:
        with pytest.raises(
            RuntimeError, match="Unsupported SemVer2 prerelease"
        ):
            resolve(f"1.2.3-{pre}", pre=pre, **settings)


@pytest.mark.parametrize(
    "settings",
    [
        {"prerelease": {"beta": "rc"}},
        {"prerelease": {"alpha": "beta", "beta": "alpha"}},
        {"prerelease": {"alpha": "dev"}},
        {"prerelease": {"rc": "POST"}},
        {"prerelease": {"allow-implicit-zero": "true"}},
        {"prerelease": {"preview": "beta"}},
        {"version-field": "SimpleVersion", "prerelease": {}},
        {"channel": []},
    ],
)
def test_invalid_configuration_fails_even_for_final_version(
    resolve: Callable[..., dict], settings: dict
) -> None:
    """Reject invalid settings before applying the final version."""
    with pytest.raises((TypeError, ValueError), match=r"prerelease|channel"):
        resolve(**settings)


@pytest.mark.parametrize(
    ("version", "facts", "diagnostic"),
    [
        ("1.2.3", {"overrides": {"VersionFileFound": False}}, "version.json"),
        (
            "1.2.3",
            {"overrides": {"VersionOptions": {}}},
            "VersionHeightPosition",
        ),
        ("1.2.3", {"overrides": {"VersionHeight": True}}, "VersionHeight"),
        ("1.2.3", {"height": 1, "offset": -2}, "negative"),
        ("1.2.3", {"pre": "alpha.0"}, "differs"),
        ("1.2.3", {"metadata": ["missing"]}, "BuildMetadata"),
        (
            "1.2.3-beta.1.x",
            {"public": False, "pre": "beta.1"},
            "version commit",
        ),
        (
            "1.2.3-beta.1.gaa.gbb",
            {"public": False, "pre": "beta.1"},
            "version commit",
        ),
        (
            "1.2.3-dev.1.gaa",
            {"public": False, "pre": "dev.1"},
            "development suffix",
        ),
        ("1.2.3-1", {"pre": "1"}, "Unsupported SemVer2 prerelease"),
        ("1.2.3-post.1", {"pre": "post.1"}, "Unsupported SemVer2 prerelease"),
    ],
)
def test_payload_failure_does_not_write_version_file(
    resolve: Callable[..., dict],
    tmp_path: Path,
    version: str,
    facts: dict,
    diagnostic: str,
) -> None:
    """Keep source-aware errors and leave existing files intact."""
    output = tmp_path / "version.txt"
    output.write_text("prior")
    with pytest.raises(RuntimeError, match=diagnostic) as caught:
        resolve(version, write={"file": output.name}, **facts)
    assert isinstance(caught.value.__cause__, NbgvVersionNormalizationError)
    assert output.read_text() == "prior"


def test_public_index_rejects_local_identity_and_shares_epoch_rules(
    resolve: Callable[..., dict],
) -> None:
    """Keep explicit opt-in policy and canonicalize an epoch exactly once."""
    assert resolve(epoch=0, channel="public-index")["version"] == "1.2.3"
    assert resolve(epoch=2, channel="public-index")["version"] == "2!1.2.3"
    for value, facts in [
        ("1.2.3-gaa", {"public": False}),
        ("1.2.3+abc", {"metadata": ["abc"]}),
    ]:
        with pytest.raises(RuntimeError, match="public-index"):
            resolve(value, channel="public-index", **facts)


@pytest.mark.parametrize(
    "suffix",
    ["alpha", "preview.2", "1", "post.1", "beta.01", "beta.1.0", "gabc123"],
)
def test_string_helper_does_not_guess_semver2_suffixes(suffix: str) -> None:
    """Use producer grammar for SemVer2 and preserve Python input parsing."""
    with pytest.raises(NbgvVersionNormalizationError, match="SemVer2"):
        normalize_version_field(f"1.2.3-{suffix}", field="SemVer2")
    assert normalize_version_field("1.2.3-1", field="pep440") == "1.2.3.post1"


def test_nuget_uses_same_pipeline_and_raw_selection(
    resolve: Callable[..., dict], tmp_path: Path
) -> None:
    """Verify identical semantics and provided metadata on the NuGet path."""
    raw = "1.2.3-beta.1.u0481029+Build.007"
    facts = {
        "pre": "beta.1",
        "public": False,
        "metadata": ["Build.007"],
        "overrides": {
            "NuGetPackageVersion": raw,
            "VersionOptions": {
                "Version": {"VersionHeightPosition": 3},
                "GitCommitIdPrefix": "u",
                "NuGetPackageVersion": {"SemVer": 2.0},
            },
        },
    }
    normal = resolve(raw, **facts)
    nuget = resolve(
        raw,
        **facts,
        **{
            "version-field": " NuGet-Package-Version ",
            "write": {"file": "version"},
        },
    )
    assert nuget == normal
    assert nuget["version"] == "1.2.3b1.dev7+u0481029.build.7"
    assert (tmp_path / "version").read_text() == raw + "\n"


@pytest.mark.parametrize("name", ["SimpleVersion", "version"])
def test_numeric_selection_and_exact_template_binding(
    resolve: Callable[..., dict], tmp_path: Path, name: str
) -> None:
    """Use public numeric values and keep the .NET alias in the metadata."""
    result = resolve(
        overrides={
            "SimpleVersion": "1.2.3",
            "Version": "1.2.3.7",
            "VersionRevision": 7,
        },
        **{
            "version-field": name,
            "epoch": 0,
            "write": {
                "file": "version.txt",
                "template": "{version}|{Version}|{normalized_version}",
            },
            "template-fields": {"version-tuple": {"fields": ["version"]}},
        },
    )
    expected = {"SimpleVersion": "1.2.3", "version": "1.2.3.7"}[name]
    assert result["version"] == expected
    assert result["metadata"]["version"] == "1.2.3.7"
    assert result["template_fields"]["version_tuple"] == '("1.2.3.7",)'
    assert (tmp_path / "version.txt").read_text() == (
        f"{expected}|1.2.3.7|{expected}\n"
    )


@pytest.mark.parametrize(
    ("raw", "pre", "field", "extra", "diagnostic"),
    [
        (
            "1.2.3",
            "",
            "NpmPackageVersion",
            {"NpmPackageVersion": "1.2.4"},
            "exactly",
        ),
        ("1.2.3", "", "SemVer2", {"semver2": "1.2.3"}, "Ambiguous"),
        ("1.2.3", "", "SemVer2", {"BuildNumber": True}, "BuildNumber"),
        ("1.2.3", "", "SemVer2", {"VersionMinor": 9}, "VersionMinor"),
        (
            "1.2.3-beta.1",
            "beta.1",
            "SimpleVersion",
            {"SimpleVersion": "1.2.3"},
            "public final",
        ),
        (
            "1.2.3",
            "",
            "Version",
            {"Version": "1.2.3.4", "VersionRevision": 4},
            "VersionRevision",
        ),
        (
            "1.2.3",
            "",
            "NuGetPackageVersion",
            {
                "NuGetPackageVersion": "1.2.3",
                "VersionOptions": {
                    "Version": {"VersionHeightPosition": 3},
                    "NuGetPackageVersion": {"SemVer": 2, "Precision": 3},
                },
            },
            "Build precision",
        ),
    ],
)
def test_b_rejects_inconsistent_metadata_before_writing(  # noqa: PLR0913, PLR0917
    resolve: Callable[..., dict],
    tmp_path: Path,
    raw: str,
    pre: str,
    field: str,
    extra: dict,
    diagnostic: str,
) -> None:
    """Reject inconsistent facts and keep an existing file intact."""
    existing = tmp_path / "version.txt"
    existing.write_text("old\n")
    with pytest.raises(RuntimeError, match=diagnostic) as error:
        resolve(
            raw,
            pre=pre,
            overrides=extra,
            **{
                "version-field": field,
                "write": {"file": "version.txt"},
            },
        )
    assert isinstance(error.value.__cause__, NbgvVersionNormalizationError)
    assert existing.read_text() == "old\n"


def test_mapped_hatch_tuple_uses_source_phase_and_preserves_commit(
    resolve: Callable[..., dict],
) -> None:
    """Render a mapped source phase independently of promotion."""
    result = resolve(
        "1.2.3-preview.2.gaaaa",
        pre="preview.2",
        public=False,
        prerelease={"beta": "preview"},
        overrides={"GitCommitIdShort": "0481029"},
        **{
            "template-fields": {
                "version-tuple": {
                    "fields": [
                        "prerelease-version-no-leading-hyphen",
                        "git_commit_id_short",
                    ],
                    "normalized-prerelease": True,
                }
            }
        },
    )
    assert result["version"] == "1.2.3b2.dev7+gaaaa"
    assert result["template_fields"]["version_tuple"] == '("b2", "0481029")'


@pytest.mark.parametrize(
    ("raw", "alias", "template"),
    [
        ("Version", "version", "{version}|{Version}"),
        ("GitCommitId", "git_commit_id", "{git_commit_id}|{GitCommitId}"),
        ("CustomValue", "custom-value", "{custom_value}|{CustomValue}"),
    ],
)
def test_template_alias_collision_fails_without_overwriting(
    resolve: Callable[..., dict],
    tmp_path: Path,
    raw: str,
    alias: str,
    template: str,
) -> None:
    """Reject conflicting producer names even when SemVer2 is selected."""
    output = tmp_path / "version.txt"
    output.write_text("old\n")
    with pytest.raises(RuntimeError, match="Ambiguous NBGV metadata alias"):
        resolve(
            overrides={raw: "original", alias: "colliding"},
            write={"file": "version.txt", "template": template},
        )
    assert output.read_text() == "old\n"
