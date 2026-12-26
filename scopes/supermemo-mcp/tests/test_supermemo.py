"""Synthetic inputs for the process helper and the source menu diagnostic."""

import ctypes
import io
import json
from contextlib import redirect_stdout
from importlib import import_module
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import psutil
import pytest
from repo.tests.tlc import expect_invariant, expect_states, run_tlc

OWNER = Path(__file__).resolve().parents[1]
PAIRS = {1: (11, 21), 2: (11, 22), 3: (12, 21)}
GAP, OTHER, MISSING, EMPTY = 4, 5, 6, 7
WAIT = 4
TEMPORAL_VIOLATION = 13
SAMPLES = {
    **PAIRS,
    GAP: (None, None),
    OTHER: (14, 21),
    MISSING: (11, None),
    EMPTY: (11, 23),
}


@pytest.fixture
def monitor(monkeypatch):
    """Load this checkout's program without starting its Windows reader."""
    monkeypatch.syspath_prepend(str(OWNER / "src"))
    monkeypatch.syspath_prepend(str(OWNER / "diagnostics"))
    program = import_module("menu_info_monitor")
    windows = import_module("supermemo_mcp.windows_api")
    assert program.__file__ is not None
    assert Path(program.__file__) == OWNER / "diagnostics/menu_info_monitor.py"
    assert windows.__file__ is not None
    assert Path(windows.__file__) == OWNER / "src/supermemo_mcp/windows_api.py"
    return program, windows


class ProcessRow:
    """A single materialized psutil observation, never a host PID lookup."""

    def __init__(self, name):
        """Store the supplied name or row failure."""
        self.name = name

    @property
    def info(self):
        """Decouple process names from executable paths."""
        if isinstance(self.name, Exception):
            raise self.name
        return {"name": self.name, "exe": "sm19.exe"}


def test_process_selection(monkeypatch):
    """SM-001: compare identity, absence and ambiguity in every short table."""
    monkeypatch.syspath_prepend(str(OWNER / "src"))
    module = import_module("supermemo_mcp")
    assert module.__file__ is not None
    assert Path(module.__file__) == OWNER / "src/supermemo_mcp/__init__.py"
    valid = ("sm18.exe", "SM19.EXE")
    cases = (
        *valid,
        "sm18.exe.old",
        "sm17.exe",
        "other.exe",
        "",
        None,
        psutil.NoSuchProcess(19),
        psutil.AccessDenied(18),
    )
    rows: list[ProcessRow] = []

    def snapshot(attrs):
        assert "name" in attrs
        return iter(rows)

    monkeypatch.setattr(psutil, "process_iter", snapshot)
    for length in range(4):
        for names in product(cases, repeat=length):
            rows = [ProcessRow(name) for name in names]
            matches = [row for row in rows if row.name in valid]
            if len(matches) > 1:
                with pytest.raises(RuntimeError, match="multiple SuperMemo"):
                    module.find_sm_processes()
            else:
                found = module.find_sm_processes()
                assert found is (matches[0] if matches else None), names


def observations(tmp_path, model, expected):
    """Read fresh terminal rows, including empty input."""
    trace = tmp_path / "rows"
    result = run_tlc(OWNER, tmp_path, model, model, trace=trace)
    expect_states(result, expected, branches=1)
    assert "temporal properties for the complete state space" in result.stdout
    for line in trace.read_text().splitlines():
        assert line.startswith("<<")
        assert line.endswith(">>")
        yield json.loads("[" + line[2:-2] + "]")


@pytest.mark.tlc
@pytest.mark.parametrize(
    "fault",
    [
        "Repeat",
        "WindowOnly",
        "MenuOnly",
        "KeepOld",
        "ClearGap",
        "IgnoreStop",
        "DropBuffer",
    ],
)
def test_faults(fault, tmp_path):
    """Distinguish each specific violation from an arbitrary TLC error."""
    if fault == "DropBuffer":
        result = run_tlc(OWNER, tmp_path, "LabelOracle", fault)
        expect_invariant(result, "SizedRead")
    else:
        result = run_tlc(OWNER, tmp_path, "PopupOracle", fault)
        if fault == "IgnoreStop":
            assert result.returncode == TEMPORAL_VIOLATION, result.stdout
            assert "Temporal properties were violated" in result.stdout
            assert "Stuttering" in result.stdout
        else:
            expect_invariant(result, "ExactDisplay")


def desktop(program):
    """Use the actual popup check and reader with only synthetic handles."""
    api = object.__new__(program.WindowsAPI)
    api.get_window_class_name = lambda w: (
        "Other" if w == SAMPLES[OTHER][0] else "#32768"
    )
    api.get_window_text = lambda _w: "Example"
    api.get_window_rect = api.get_client_rect = lambda _w: None
    api.is_window_visible = api.is_window_enabled = lambda _w: True
    api.get_window_thread_process_id = lambda _w: None
    api.get_window_ancestor_chain = lambda _w: []
    api.get_comprehensive_window_info = lambda _w: {}
    return api


def play(program, api, polls):
    """Split real console output at the start of each poll."""
    stream = io.StringIO()
    frames = []

    def cursor():
        frames.append(stream.getvalue())
        stream.seek(0)
        stream.truncate()
        if len(frames) == len(polls) + 1:
            raise KeyboardInterrupt
        return len(frames), 0

    api.get_cursor_pos = cursor
    api.get_window_from_point = lambda x, _y: SAMPLES[polls[x - 1]][0]
    api.get_menu_handle = lambda _w: SAMPLES[polls[len(frames) - 1]][1]
    api.get_menu_item_count = lambda h: int(h != SAMPLES[EMPTY][1])
    api.get_menu_item_state = lambda *_: 0
    api.get_menu_item_text = lambda *_: f"Poll {len(frames)}"
    api.get_menu_item_id = lambda *_: 401
    with redirect_stdout(stream):
        program.main()
    assert stream.getvalue().strip() == "监控已停止"
    return frames[1:]


@pytest.mark.tlc
def test_monitor_histories(tmp_path, monitor, monkeypatch):
    """SM-002: require the right output at each step, not just a final ID."""
    program, _ = monitor
    api = desktop(program)
    monkeypatch.setattr(program, "WindowsAPI", lambda: api)
    monkeypatch.setattr(program, "time", SimpleNamespace(sleep=lambda _: None))
    pending = {w for n in range(4) for w in product(SAMPLES, repeat=n)}
    for row in observations(tmp_path, "PopupOracle", 800):
        size = len(row) // 2
        polls, outputs = tuple(row[:size]), row[size:]
        pending.remove(polls)
        frames = play(program, api, polls)
        for poll, (event, frame) in enumerate(
            zip(outputs, frames, strict=True), 1
        ):
            if not event:
                assert not frame, polls
                continue
            assert frame.count("\033[2J\033[H") == 1, polls
            if event == WAIT:
                assert frame.count("等待菜单...") == 1, polls
                assert "菜单ID:" not in frame, polls
            else:
                assert frame.count("菜单ID:") == 1, polls
                hwnd, menu = PAIRS[event]
                assert f"菜单ID: HWND:{hwnd:08X}-HMENU:{menu:08X}\n" in frame, (
                    polls
                )
                assert f"1: Poll {poll} (ID: 401)\n" in frame, polls
                assert "等待菜单..." not in frame
    assert not pending


def menu_item(pointer, windows):
    """Read only a byref argument backed by this test's item structure."""
    item = pointer._obj  # noqa: SLF001
    assert isinstance(item, windows.MENUITEMINFO)
    assert item.cbSize == ctypes.sizeof(item)
    return item


def test_displayed_items(monitor):
    """SM-003: a failed state read is not a mask with every bit set."""
    program, windows = monitor
    api = desktop(program)
    masks = [None, 0x108B, 0, 0x1008, 8, 0x80, 1, 2, 0x1000]
    labels = [
        "Alpha",
        "Beta",
        "{Separator}",
        "{Owner-drawn: ID=5}",
        "A",
        "B",
        "C",
        "D",
        "E",
    ]

    def state(_menu, index, by_position, pointer):
        info = menu_item(pointer, windows)
        if not by_position or info.fMask != 1 or masks[index] is None:
            return False
        info.fState = masks[index]
        return True

    api.user32 = SimpleNamespace(
        GetMenuItemInfoW=state,
        GetMenuItemCount=lambda _: len(masks),
        GetMenuItemID=lambda _m, i: (
            0xFFFFFFFF if labels[i] == "{Separator}" else 402 + i
        ),
        SendMessageW=lambda *_: 21,
    )
    api.get_menu_item_text = lambda _m, index: labels[index]
    view = object.__new__(program.MenuInfoMonitor)
    view.api = api
    output = view.format_output(view.get_menu_info(11))
    assert output.split("=== 菜单状态信息 ===\n")[1].splitlines() == [
        "1: Unknown",
        "2: Checked Default Disabled Grayed Highlight",
        "3: Enabled",
        "4: Checked Default",
        "5: Checked",
        "6: Highlight",
        "7: Grayed",
        "8: Disabled",
        "9: Default",
        "=== 菜单文本和ID ===",
        "1: Alpha (ID: 402)",
        "2: Beta (ID: 403)",
        "3: Separator (ID: -1)",
        "4: Owner-drawn (ID: 405)",
        "5: A (ID: 406)",
        "6: B (ID: 407)",
        "7: C (ID: 408)",
        "8: D (ID: 409)",
        "9: E (ID: 410)",
    ]


def sized_read(windows, monkeypatch, probe, reply):
    """Observe a synchronous label query without calling any system DLL."""
    calls = []
    buffers = []
    label = "&Open界"

    def allocate(n):
        buffers.append(ctypes.create_unicode_buffer(n))
        return buffers[-1]

    def get_info(menu, position, by_position, pointer):
        info = menu_item(pointer, windows)
        assert (menu, position, by_position) == (21, 1, True)
        assert info.fMask & 0x40  # MIIM_STRING
        if info.dwTypeData is None:
            calls.append("query" if not calls else "measure")
            info.cch = 0 if probe and len(calls) == 1 else len(label)
            return True
        buffer = buffers[-1]
        assert len(label) < info.cch <= len(buffer)
        buffer.value = label if reply == "text" else " " * len(label)
        assert info.dwTypeData == buffer.value
        calls.append("read")
        return reply != "fail"

    monkeypatch.setattr(windows, "create_unicode_buffer", allocate)
    api = object.__new__(windows.WindowsAPI)
    api.user32 = SimpleNamespace(GetMenuItemInfoW=get_info)
    return api.get_menu_item_text(21, 1), calls


@pytest.mark.tlc
def test_sized_labels(tmp_path, monitor, monkeypatch):
    """SM-006: compare real buffer transfer, ordered calls and text with TLC."""
    _, windows = monitor
    labels = {
        "text": "Open界",
        "blank": "{Empty Text}",
        "fail": "{GetMenuItemInfo failed: pos=1}",
    }
    pending = set(product((0, 1), labels))
    for probe, reply, outcome, *calls in observations(
        tmp_path, "LabelOracle", 21
    ):
        pending.remove((probe, reply))
        actual, observed = sized_read(windows, monkeypatch, probe, reply)
        assert observed == calls
        assert actual == labels[outcome]
    assert not pending


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        (0x800, "{Separator}"),
        (0x100, "{Owner-drawn: ID=55}"),
        (0x004, "{Bitmap: ID=55}"),
        (0, "File"),
        (None, "File"),
    ],
)
def test_other_labels(monitor, kind, expected):
    """SM-006: check both fallback paths and non-string descriptions."""
    _, windows = monitor

    def get_info(_menu, _index, _by_position, pointer):
        info = menu_item(pointer, windows)
        # Use native bit values, not constants from the wrapper.
        if info.fMask & 0x100:  # MIIM_FTYPE
            info.fType = kind or 0
        if info.fMask & 0x02:  # MIIM_ID
            info.wID = 55
        return kind is not None

    def fallback(_menu, _index, buffer, _capacity, _mode):
        buffer.value = "F&ile"
        return len(buffer.value)

    api = object.__new__(windows.WindowsAPI)
    api.user32 = SimpleNamespace(
        GetMenuItemInfoW=get_info, GetMenuStringW=fallback
    )
    assert api.get_menu_item_text(21, 1) == expected
