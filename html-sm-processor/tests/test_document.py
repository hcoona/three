"""Check HTML-002 through the application entry point with local input."""

import base64
import runpy
import sys
from pathlib import Path
from typing import NoReturn

import niquests
import pytest
from bs4 import BeautifulSoup

PNG = b"\x89PNG\r\n\x1a\n"


def test_document_renders_local_images(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep equation numbers and distinguish inline from linked PNG data."""

    def offline(*_args: object, **_kwargs: object) -> NoReturn:
        pytest.fail("Local rendering must not make an HTTP request")

    monkeypatch.setattr(niquests, "get", offline)
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="6" height="6">'
        b'<circle cx="3" cy="3" r="2"/></svg>'
    )
    source = tmp_path / "lesson.html"
    source.write_text(
        '<html><body><img src="data:image/svg+xml;base64,'
        + base64.b64encode(svg).decode("ascii")
        + r'"><span class="math">\(a^2\)</span>'
        + r'<div class="math">\[a=b\]<span class="eqno">(1)</span></div>'
        + "</body></html>",
        encoding="utf-8",
    )
    output = tmp_path / "processed lesson"
    entry = Path(__file__).resolve().parents[1] / "main.py"
    monkeypatch.setattr(
        sys,
        "argv",
        [str(entry), str(source), "--output_directory", str(output)],
    )
    runpy.run_path(str(entry), run_name="__main__")

    result = output / source.name
    page = BeautifulSoup(result.read_text(encoding="utf-8"), "lxml")
    diagram, inline, equation = page.select("img")
    assert inline["data-latex"] == r"\(a^2\)"
    encoded = str(inline["style"]).split("data:image/png;base64,")[1]
    data = base64.b64decode(encoded.split(")")[0], validate=True)
    assert data.startswith(PNG)
    assert equation["alt"] == r"\[a=b\]"
    assert [n.get_text() for n in page.select("div.math .eqno")] == ["(1)"]
    images = {output / str(tag["src"]) for tag in (diagram, equation)}
    assert diagram["src"] != equation["src"]
    assert set(output.iterdir()) == {result, *images}
    for path in images:
        assert path.read_bytes().startswith(PNG)
