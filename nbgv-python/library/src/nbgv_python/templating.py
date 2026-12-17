# SPDX-FileCopyrightText: 2025 Shuai Zhang
# SPDX-License-Identifier: LGPL-3.0-or-later WITH LGPL-3.0-linking-exception

"""Utilities for building template fields from NBGV metadata."""

from __future__ import annotations

import math
from ast import parse
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from packaging.version import Version

from .models import GitVersion, metadata_key, package_metadata
from .projection import PrereleaseProfile
from .versioning import normalize_version_field

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_NBGV_FIELDS: tuple[str, ...] = (
    "VersionMajor",
    "VersionMinor",
    "BuildNumber",
    "PrereleaseVersionNoLeadingHyphen",
)


@dataclass(frozen=True, slots=True)
class VersionTupleConfig:
    """Options controlling how the version tuple is rendered."""

    mode: str = "nbgv"
    fields: tuple[str, ...] = DEFAULT_NBGV_FIELDS
    epoch: bool | None = None
    double_quote: bool = True
    normalized_prerelease: bool = False


@dataclass(frozen=True, slots=True)
class TemplateFieldsConfig:
    """Configuration for template-field construction."""

    version_tuple: VersionTupleConfig = VersionTupleConfig()


def build_template_fields(
    *,
    version: str,
    version_info: dict[str, Any],
    normalized_version: str | None = None,
    config: TemplateFieldsConfig | None = None,
) -> dict[str, Any]:
    """Produce template fields from the original producer keys."""
    normalized = (
        normalize_version_field(version, field="SemVer2")
        if normalized_version is None
        else normalize_version_field(normalized_version, field="pep440")
    )
    return bind_template_fields(
        version=version,
        normalized=normalized,
        metadata=package_metadata(GitVersion.from_payload(version_info)),
        raw_info=version_info,
        config=config or TemplateFieldsConfig(),
        profile=PrereleaseProfile(),
    )


def bind_template_fields(  # noqa: PLR0913
    *,
    version: str,
    normalized: str,
    metadata: Mapping[str, Any],
    raw_info: Mapping[str, object],
    config: TemplateFieldsConfig,
    profile: PrereleaseProfile,
) -> dict[str, Any]:
    """Bind synthetic fields after metadata and render the selected tuple."""
    tuple_config = config.version_tuple
    if tuple_config.mode.lower() == "pep440":
        tuple_text = _render_pep440_tuple(normalized, tuple_config)
    else:
        tuple_text = _render_nbgv_tuple(raw_info, tuple_config, profile)
    return {
        **metadata,
        "version": version,
        "normalized_version": normalized,
        "version_tuple": tuple_text,
    }


def _render_nbgv_tuple(
    info: Mapping[str, object],
    config: VersionTupleConfig,
    profile: PrereleaseProfile,
) -> str:
    components: list[str] = []
    for field in config.fields:
        try:
            key = metadata_key(info, field)
            value = info[key]
            if value is None or (isinstance(value, str) and not value):
                continue
            if config.normalized_prerelease and key.lower().replace(
                "-", "_"
            ) in {
                "prereleaseversionnoleadinghyphen",
                "prerelease_version_no_leading_hyphen",
            }:
                value = _normalized_source_prerelease(value, profile)
            component = _format_component(
                value, double_quote=config.double_quote
            )
            if isinstance(value, (list, dict)):
                # Include the enclosing tuple in Python's syntax check.
                parse(f"({component},)", mode="eval")
            components.append(component)
        except KeyError as exc:
            msg = (
                f"Version tuple field {field!r} was not emitted "
                "by 'nbgv get-version'."
            )
            raise RuntimeError(msg) from exc
        except (TypeError, ValueError, RecursionError, SyntaxError) as exc:
            msg = f"Cannot render version tuple field {field!r}: {exc}"
            raise RuntimeError(msg) from exc
    return _format_tuple(components)


def _normalized_source_prerelease(
    value: object, profile: PrereleaseProfile
) -> str:
    if not isinstance(value, str):
        msg = "Expected a source prerelease string"
        raise TypeError(msg)
    return profile.suffix(value).removeprefix(".")


def _render_pep440_tuple(value: str, config: VersionTupleConfig) -> str:
    parsed = Version(value)
    components: list[str] = []
    include_epoch = False
    if config.epoch is True:
        include_epoch = True
    elif config.epoch is False:
        include_epoch = False
    elif parsed.epoch != 0:
        include_epoch = True
    if include_epoch:
        components.append(str(parsed.epoch))
    components.extend(str(number) for number in parsed.release)
    if parsed.pre:
        components.append(
            _quote(
                f"{parsed.pre[0]}{parsed.pre[1]}",
                double_quote=config.double_quote,
            )
        )
    if parsed.post is not None:
        components.append(_quote("post", double_quote=config.double_quote))
        components.append(str(parsed.post))
    if parsed.dev is not None:
        components.append(_quote("dev", double_quote=config.double_quote))
        components.append(str(parsed.dev))
    if parsed.local is not None:
        components.append(_quote("+", double_quote=config.double_quote))
        components.append(
            _quote(parsed.local, double_quote=config.double_quote)
        )
    return _format_tuple(components)


def _format_tuple(parts: list[str]) -> str:
    inner = ", ".join(parts)
    if not parts:
        return "()"
    if len(parts) == 1:
        return f"({inner},)"
    return f"({inner})"


def _format_component(value: object, *, double_quote: bool) -> str:
    if value is None or type(value) in {bool, int}:
        return repr(value)
    if type(value) is float and math.isfinite(value):
        return repr(value)
    if isinstance(value, str):
        return _quote(value, double_quote=double_quote)
    if isinstance(value, list):
        items = (
            _format_component(item, double_quote=double_quote) for item in value
        )
        return "[" + ", ".join(items) + "]"
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        members = (
            _quote(key, double_quote=double_quote)
            + ": "
            + _format_component(item, double_quote=double_quote)
            for key, item in value.items()
        )
        return "{" + ", ".join(members) + "}"
    msg = "Expected JSON values with finite numbers and string object keys"
    raise ValueError(msg)


def _quote(text: str, *, double_quote: bool) -> str:
    quote = '"' if double_quote else "'"
    literal = repr(text)
    if literal[0] == quote:
        return literal
    escaped = literal[1:-1].replace(quote, "\\" + quote)
    return quote + escaped + quote


__all__ = [
    "DEFAULT_NBGV_FIELDS",
    "TemplateFieldsConfig",
    "VersionTupleConfig",
    "build_template_fields",
]
