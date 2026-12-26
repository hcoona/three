"""Exercise the shipped reader and writer from isolated consumers."""

import json
import subprocess
import zlib
from itertools import product
from pathlib import Path
from struct import pack
from zipfile import ZipFile

import pytest
from repo.tests.library import build_consumer, check_package
from repo.tests.tlc import expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
PACKAGE = "IO.Github.Hcoona.Pngcs"
SIGNATURE = b"\x89PNG\r\n\x1a\n"
HEADER = pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0)
PIXELS = [[20, 2, 15, 0, 1, 228, 255, 77], [125, 1, 128, 255, 5, 0, 17, 58]]
SVG = [
    None,
    '<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg">\r\n<title>é谱\\𝄞</title>\n</svg>',
]


@pytest.fixture(scope="module")
def package(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    work = tmp_path_factory.mktemp("png")
    archive = check_package(
        OWNER,
        work,
        "Hjg.Pngcs",
        PACKAGE,
        frameworks=("netstandard2.0", "netstandard2.1", "net10.0", "net11.0"),
    )
    return archive, work / "consumer" / "colors.png"


def test_package_round_trip(package: tuple[Path, Path]) -> None:
    archive, image = package
    with ZipFile(archive) as contents:
        for name in ("LICENSE.APACHE.txt", "NOTICE"):
            assert contents.read(name) == (OWNER / name).read_bytes()
    assert image.read_bytes().startswith(SIGNATURE)


def cases() -> list[list[int]]:
    rows = json.loads((OWNER / "verification/chunks.json").read_bytes())
    assert [(m, p) for m, p, *_ in rows] == list(product(range(3), repeat=2))
    for row in rows:
        assert len(row) == 7 and all(
            type(n) is int and n in range(3) for n in row
        )
    return rows


def chunk(kind: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(kind + data)
    return pack(">I", len(data)) + kind + data + pack(">I", crc)


def carrier(svg: str | None) -> bytes:
    # Independent inputs: a writer and reader agreeing on a private
    # corruption cannot turn it into a successful copy.
    mark = b"" if svg is None else chunk(b"svGi", svg.encode())
    raw = b"".join(b"\0" + bytes(row) for row in PIXELS)
    return (
        SIGNATURE
        + chunk(b"IHDR", HEADER)
        + mark
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def symbol(value: str | None) -> int:
    # Map observations back to the model. Two equal examples cannot
    # stand for two distinct values, even if both client labels survive.
    if value is None:
        return 0
    assert value in SVG[1:], f"Unexpected svGi observation: {value!r}"
    return SVG.index(value, 1)


def positions(data: bytes) -> list[int]:
    """Inspect only our tiny outputs; allow different IDAT splits."""
    assert data.startswith(SIGNATURE + chunk(b"IHDR", HEADER))
    assert data.endswith(chunk(b"IEND", b""))
    slots = [0, 0]
    side = 0
    offset = len(SIGNATURE)
    while offset < len(data):
        size = int.from_bytes(data[offset : offset + 4])
        kind = data[offset + 4 : offset + 8]
        body = data[offset + 8 : offset + 8 + size]
        end = offset + 12 + size
        assert data[offset:end] == chunk(kind, body)
        if kind == b"svGi":
            assert not slots[side], "Duplicate svGi"
            slots[side] = symbol(body.decode())
        elif kind == b"IDAT":
            side = 1
        elif kind == b"IEND":
            assert end == len(data)
        offset = end
    assert side == 1 and offset == len(data)
    return slots


def test_editable_chunk(package: tuple[Path, Path], tmp_path: Path) -> None:
    """PNG-002: check actual bytes separately from the typed read prefix."""
    archive, _ = package
    output = build_consumer(
        tmp_path, OWNER / "tests/fixtures/Overlay.cs.in", {PACKAGE: archive}
    )
    with ZipFile(archive) as contents:
        assert (output / "Hjg.Pngcs.dll").read_bytes() == contents.read(
            "lib/net11.0/Hjg.Pngcs.dll"
        )

    for index, svg in enumerate(SVG):
        (tmp_path / f"input-{index}.png").write_bytes(carrier(svg))
    lines = subprocess.check_output(
        ["dotnet", output / "Consumer.dll"],
        cwd=tmp_path,
        input=json.dumps(SVG) + "\n",
        text=True,
    ).splitlines()
    for expected, line in zip(cases(), lines, strict=True):
        mode, payload, front, back, *looks = expected
        image = tmp_path / f"output-{mode}-{payload}.png"
        sealed = image.with_suffix(".png.end").read_bytes()
        assert image.read_bytes() == sealed, f"{image.name} changed after End"
        assert positions(sealed) == [front, back], image.name
        result = json.loads(line)
        assert (result["mode"], result["payload"]) == (mode, payload)
        assert result["pixels"] == PIXELS
        assert symbol(result["reopened"]) == looks[0], image.name
        assert [symbol(v) for v in result["seen"]] == looks, image.name


@pytest.mark.tlc
def test_chunk_oracle(tmp_path: Path) -> None:
    trace = tmp_path / "expected"
    result = run_tlc(
        OWNER,
        tmp_path,
        "ChunkOracle",
        "ChunkOracle",
        trace=trace,
        fingerprint=0,
    )
    expect_states(result, 63, branches=1)
    assert (
        "Checking temporal properties for the complete state space "
        "with 63 total distinct states" in result.stdout
    )
    assert "Finished checking temporal properties" in result.stdout
    expected = ["<<" + ", ".join(map(str, row)) + ">>" for row in cases()]
    assert sorted(trace.read_text().splitlines()) == expected


@pytest.mark.tlc
@pytest.mark.parametrize(
    "config,wire,observed",
    [
        ("LateChunk", "0, 1", 0),
        ("OpaqueChunk", "1, 0", 3),
        ("CopyDespiteNone", "1, 0", 1),
    ],
    ids=["LateChunk", "OpaqueChunk", "CopyDespiteNone"],
)
def test_chunk_fault(
    tmp_path: Path, config: str, wire: str, observed: int
) -> None:
    result = run_tlc(OWNER, tmp_path, "ChunkOracle", config, fingerprint=0)
    assert result.returncode == 13, result.stdout
    assert "Action property Refines is violated." in result.stdout
    last = result.stdout.split("\nState ")[-1]
    assert f"wire = <<{wire}>>" in last
    assert "payload = 1" in last
    assert f"mode = {2 if config == 'CopyDespiteNone' else 0}" in last
    assert f"observations = <<{observed}>>" in last
