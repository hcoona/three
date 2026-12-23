"""Inspect Windows menus, cursor position and related windows via ctypes."""

import ctypes
import sys
from ctypes import POINTER, Structure, byref, create_unicode_buffer, wintypes
from typing import Any, cast


class MenuFlags:
    """Menu item state flags."""

    MFS_ENABLED = 0
    MFS_CHECKED = 8
    MFS_DEFAULT = 0x1000
    MFS_DISABLED = 2
    MFS_GRAYED = 1
    MFS_HILITE = 0x80


class WindowMessages:
    """Window message identifiers."""

    MN_GETHMENU = 0x01E1


class MenuItemMask:
    """Fields requested from a menu item."""

    MIIM_STATE = 0x00000001
    MIIM_ID = 0x00000002
    MIIM_SUBMENU = 0x00000004
    MIIM_CHECKMARKS = 0x00000008
    MIIM_TYPE = 0x00000010
    MIIM_DATA = 0x00000020
    MIIM_STRING = 0x00000040
    MIIM_BITMAP = 0x00000080
    MIIM_FTYPE = 0x00000100


class WindowLongIndex:
    """Indices for GetWindowLong."""

    GWL_STYLE = -16
    GWL_EXSTYLE = -20
    GWL_ID = -12
    GWL_USERDATA = -21


class WindowStyles:
    """Basic window style bits."""

    WS_VISIBLE = 0x10000000
    WS_CHILD = 0x40000000
    WS_POPUP = 0x80000000
    WS_OVERLAPPED = 0x00000000
    WS_CAPTION = 0x00C00000


class ExtendedWindowStyles:
    """Extended window style bits."""

    WS_EX_TOPMOST = 0x00000008
    WS_EX_TOOLWINDOW = 0x00000080
    WS_EX_LAYERED = 0x00080000


class GetWindowCommand:
    """GetWindow relationships."""

    GW_HWNDFIRST = 0
    GW_HWNDLAST = 1
    GW_HWNDNEXT = 2
    GW_HWNDPREV = 3
    GW_OWNER = 4
    GW_CHILD = 5
    GW_ENABLEDPOPUP = 6


class GetAncestorFlags:
    """GetAncestor relationships."""

    GA_PARENT = 1
    GA_ROOT = 2
    GA_ROOTOWNER = 3


class ProcessAccess:
    """Process query access flags."""

    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_VM_READ = 0x0010
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class ChildWindowFromPointFlags:
    """ChildWindowFromPointEx search options."""

    CWP_ALL = 0x0000
    CWP_SKIPINVISIBLE = 0x0001
    CWP_SKIPDISABLED = 0x0002
    CWP_SKIPTRANSPARENT = 0x0004


class MENUITEMINFO(Structure):
    """Native MENUITEMINFO layout."""

    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("fMask", wintypes.UINT),
        ("fType", wintypes.UINT),
        ("fState", wintypes.UINT),
        ("wID", wintypes.UINT),
        ("hSubMenu", wintypes.HANDLE),
        ("hbmpChecked", wintypes.HBITMAP),
        ("hbmpUnchecked", wintypes.HBITMAP),
        ("dwItemData", ctypes.POINTER(wintypes.ULONG)),
        ("dwTypeData", wintypes.LPWSTR),
        ("cch", wintypes.UINT),
        ("hbmpItem", wintypes.HBITMAP),
    ]


class GUITHREADINFO(Structure):
    """Native GUITHREADINFO layout."""

    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


def _require_windows() -> None:
    if sys.platform != "win32":
        message = "WindowsAPI is only available on Windows."
        raise OSError(message)


class WindowsAPI:
    """Read Windows UI observations for the local operator."""

    def __init__(self) -> None:
        """Load the required libraries and declare their call signatures."""
        _require_windows()

        windll = getattr(ctypes, "windll", None)
        winfunctype = getattr(ctypes, "WINFUNCTYPE", None)
        if windll is None or winfunctype is None:
            message = "Windows ctypes APIs are not available."
            raise OSError(message)

        self._windll = cast("Any", windll)
        self._winfunctype = cast("Any", winfunctype)
        self.user32 = self._windll.user32
        self.kernel32 = self._windll.kernel32

        self._setup_api_prototypes()

    def _setup_api_prototypes(self) -> None:  # noqa: PLR0915
        """Declare native parameter and result types for ctypes."""
        # GetCursorPos
        self.user32.GetCursorPos.argtypes = [POINTER(wintypes.POINT)]
        self.user32.GetCursorPos.restype = wintypes.BOOL

        # WindowFromPoint
        self.user32.WindowFromPoint.argtypes = [wintypes.POINT]
        self.user32.WindowFromPoint.restype = wintypes.HWND

        # GetClassName
        self.user32.GetClassNameW.argtypes = [
            wintypes.HWND,
            wintypes.LPWSTR,
            ctypes.c_int,
        ]
        self.user32.GetClassNameW.restype = ctypes.c_int

        # SendMessage
        self.user32.SendMessageW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        self.user32.SendMessageW.restype = ctypes.c_long

        # GetMenuItemCount
        self.user32.GetMenuItemCount.argtypes = [wintypes.HANDLE]
        self.user32.GetMenuItemCount.restype = ctypes.c_int

        # GetMenuItemInfo
        self.user32.GetMenuItemInfoW.argtypes = [
            wintypes.HANDLE,
            wintypes.UINT,
            wintypes.BOOL,
            POINTER(MENUITEMINFO),
        ]
        self.user32.GetMenuItemInfoW.restype = wintypes.BOOL

        # GetMenuItemID
        self.user32.GetMenuItemID.argtypes = [wintypes.HANDLE, ctypes.c_int]
        self.user32.GetMenuItemID.restype = wintypes.UINT

        # GetLastError
        self.kernel32.GetLastError.argtypes = []
        self.kernel32.GetLastError.restype = wintypes.DWORD

        # GetParent
        self.user32.GetParent.argtypes = [wintypes.HWND]
        self.user32.GetParent.restype = wintypes.HWND

        # GetWindowText
        self.user32.GetWindowTextW.argtypes = [
            wintypes.HWND,
            wintypes.LPWSTR,
            ctypes.c_int,
        ]
        self.user32.GetWindowTextW.restype = ctypes.c_int

        # GetWindowTextLength
        self.user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        self.user32.GetWindowTextLengthW.restype = ctypes.c_int

        # GetWindowRect
        self.user32.GetWindowRect.argtypes = [
            wintypes.HWND,
            POINTER(wintypes.RECT),
        ]
        self.user32.GetWindowRect.restype = wintypes.BOOL

        # GetClientRect
        self.user32.GetClientRect.argtypes = [
            wintypes.HWND,
            POINTER(wintypes.RECT),
        ]
        self.user32.GetClientRect.restype = wintypes.BOOL

        # IsWindowVisible
        self.user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self.user32.IsWindowVisible.restype = wintypes.BOOL

        # IsWindowEnabled
        self.user32.IsWindowEnabled.argtypes = [wintypes.HWND]
        self.user32.IsWindowEnabled.restype = wintypes.BOOL

        # GetWindowLong
        self.user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32.GetWindowLongW.restype = wintypes.LONG

        # GetWindowThreadProcessId
        self.user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND,
            POINTER(wintypes.DWORD),
        ]
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD

        # GetWindow
        self.user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
        self.user32.GetWindow.restype = wintypes.HWND

        # GetAncestor
        self.user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.user32.GetAncestor.restype = wintypes.HWND

        # OpenProcess
        self.kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        self.kernel32.OpenProcess.restype = wintypes.HANDLE

        # CloseHandle
        self.kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self.kernel32.CloseHandle.restype = wintypes.BOOL

        # GetModuleBaseName
        self.psapi = self._windll.psapi
        self.psapi.GetModuleBaseNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.HMODULE,
            wintypes.LPWSTR,
            wintypes.DWORD,
        ]
        self.psapi.GetModuleBaseNameW.restype = wintypes.DWORD

        # FindWindow
        self.user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        self.user32.FindWindowW.restype = wintypes.HWND

        # EnumWindows callback type
        self.enum_windows_proc_type = self._winfunctype(
            wintypes.BOOL, wintypes.HWND, wintypes.LPARAM
        )

        # EnumWindows
        self.user32.EnumWindows.argtypes = [
            self.enum_windows_proc_type,
            wintypes.LPARAM,
        ]
        self.user32.EnumWindows.restype = wintypes.BOOL

        # GetForegroundWindow
        self.user32.GetForegroundWindow.argtypes = []
        self.user32.GetForegroundWindow.restype = wintypes.HWND

        # GetFocus
        self.user32.GetFocus.argtypes = []
        self.user32.GetFocus.restype = wintypes.HWND

        # GetActiveWindow
        self.user32.GetActiveWindow.argtypes = []
        self.user32.GetActiveWindow.restype = wintypes.HWND

        # ChildWindowFromPoint
        self.user32.ChildWindowFromPoint.argtypes = [
            wintypes.HWND,
            wintypes.POINT,
        ]
        self.user32.ChildWindowFromPoint.restype = wintypes.HWND

        # ChildWindowFromPointEx
        self.user32.ChildWindowFromPointEx.argtypes = [
            wintypes.HWND,
            wintypes.POINT,
            wintypes.UINT,
        ]
        self.user32.ChildWindowFromPointEx.restype = wintypes.HWND

        # RealChildWindowFromPoint
        self.user32.RealChildWindowFromPoint.argtypes = [
            wintypes.HWND,
            wintypes.POINT,
        ]
        self.user32.RealChildWindowFromPoint.restype = wintypes.HWND

        # GetGUIThreadInfo
        self.user32.GetGUIThreadInfo.argtypes = [
            wintypes.DWORD,
            POINTER(GUITHREADINFO),
        ]
        self.user32.GetGUIThreadInfo.restype = wintypes.BOOL

    def get_cursor_pos(self) -> tuple[int, int]:
        """Return the cursor in screen coordinates or (0, 0) on failure."""
        point = wintypes.POINT()
        if self.user32.GetCursorPos(byref(point)):
            return point.x, point.y
        return 0, 0

    def get_window_from_point(self, x: int, y: int) -> int | None:
        """Return the window at a screen position, if any."""
        point = wintypes.POINT(x, y)
        hwnd = self.user32.WindowFromPoint(point)
        return hwnd if hwnd else None

    def get_window_class_name(self, hwnd: int) -> str:
        """Return the class name or an empty string on failure."""
        buffer = create_unicode_buffer(256)
        length = self.user32.GetClassNameW(hwnd, buffer, 256)
        return buffer.value if length > 0 else ""

    def is_popup_menu(self, hwnd: int) -> bool:
        """Check for the standard popup menu class."""
        class_name = self.get_window_class_name(hwnd)
        return class_name == "#32768"

    def get_menu_handle(self, hwnd: int) -> int | None:
        """Return the popup's menu handle, if available."""
        try:
            hmenu = self.user32.SendMessageW(
                hwnd, WindowMessages.MN_GETHMENU, 0, 0
            )
            return hmenu if hmenu else None  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def get_menu_item_count(self, hmenu: int) -> int:
        """Return a nonnegative item count or zero on failure."""
        try:
            count = self.user32.GetMenuItemCount(hmenu)
            return max(0, count)
        except Exception:  # noqa: BLE001
            return 0

    def get_menu_item_state(self, hmenu: int, position: int) -> int:
        """Return the state bits at a zero-based position or -1 on failure."""
        try:
            menu_info = MENUITEMINFO()
            menu_info.cbSize = ctypes.sizeof(MENUITEMINFO)
            menu_info.fMask = MenuItemMask.MIIM_STATE

            success = self.user32.GetMenuItemInfoW(
                hmenu,
                position,
                True,  # noqa: FBT003
                byref(menu_info),
            )
            if success:
                return menu_info.fState
        except Exception:  # noqa: BLE001, S110
            pass
        return -1

    def get_menu_item_id(self, hmenu: int, position: int) -> int:
        """Return the item ID or -1 when unavailable."""
        try:
            item_id = self.user32.GetMenuItemID(hmenu, position)
            return item_id if item_id != 0xFFFFFFFF else -1  # noqa: PLR2004, TRY300
        except Exception:  # noqa: BLE001
            return -1

    def get_menu_item_text(self, hmenu: int, position: int) -> str:  # noqa: C901, PLR0911
        """Return a label, special item description or read diagnostic."""
        try:
            # Ask for metadata and text length together.
            menu_info = MENUITEMINFO()
            menu_info.cbSize = ctypes.sizeof(MENUITEMINFO)
            menu_info.fMask = (
                MenuItemMask.MIIM_STRING
                | MenuItemMask.MIIM_FTYPE
                | MenuItemMask.MIIM_ID
                | MenuItemMask.MIIM_STATE
            )
            menu_info.dwTypeData = None
            menu_info.cch = 0

            success = self.user32.GetMenuItemInfoW(
                hmenu,
                position,
                True,  # noqa: FBT003
                byref(menu_info),
            )
            if not success:
                # Use the legacy string query when item details are unavailable.
                buffer_size = 256
                buffer = create_unicode_buffer(buffer_size)
                length = self.user32.GetMenuStringW(
                    hmenu,
                    position,
                    buffer,
                    buffer_size,
                    0x400,  # MF_BYPOSITION
                )

                if length > 0 and buffer.value:
                    text = buffer.value.replace("&", "")
                    return text if text.strip() else "{Empty Text}"
                return f"{{Failed: pos={position}}}"

            # MFT_SEPARATOR = 0x800, MFT_OWNERDRAW = 0x100, MFT_BITMAP = 0x004
            if menu_info.fType & 0x800:
                return "{Separator}"
            if menu_info.fType & 0x100:
                return f"{{Owner-drawn: ID={menu_info.wID}}}"
            if menu_info.fType & 0x004:
                return f"{{Bitmap: ID={menu_info.wID}}}"

            if menu_info.cch == 0:
                # Some labels need a length-only request.
                menu_info.fMask = MenuItemMask.MIIM_STRING
                menu_info.dwTypeData = None
                menu_info.cch = 0

                success = self.user32.GetMenuItemInfoW(
                    hmenu,
                    position,
                    True,  # noqa: FBT003
                    byref(menu_info),
                )

                if not success or menu_info.cch == 0:
                    # Fall back if the length still cannot be read.
                    buffer_size = 256
                    buffer = create_unicode_buffer(buffer_size)
                    length = self.user32.GetMenuStringW(
                        hmenu,
                        position,
                        buffer,
                        buffer_size,
                        0x400,  # MF_BYPOSITION
                    )

                    if length > 0 and buffer.value:
                        text = buffer.value.replace("&", "")
                        return text if text.strip() else "{Empty Text}"
                    return f"{{No text: type={menu_info.fType:X}, id={menu_info.wID}}}"  # noqa: E501

            buffer_size = menu_info.cch + 2  # Room for termination.
            buffer = create_unicode_buffer(buffer_size)
            # Keep the array live while Win32 writes through its pointer.
            menu_info.dwTypeData = ctypes.cast(buffer, wintypes.LPWSTR)
            menu_info.cch = buffer_size

            success = self.user32.GetMenuItemInfoW(
                hmenu,
                position,
                True,  # noqa: FBT003
                byref(menu_info),
            )
            if success and buffer.value:
                text = buffer.value.replace("&", "")  # Strip accelerators.
                return text if text.strip() else "{Empty Text}"
            return f"{{GetMenuItemInfo failed: pos={position}}}"  # noqa: TRY300

        except Exception as e:  # noqa: BLE001
            return f"{{Error: {str(e)[:30]}}}"

    def get_window_text(self, hwnd: int) -> str:
        """Return the title or an empty string on failure."""
        buffer = create_unicode_buffer(512)
        length = self.user32.GetWindowTextW(hwnd, buffer, 512)
        return buffer.value if length > 0 else ""

    def get_window_text_length(self, hwnd: int) -> int:
        """Return the title length or -1 on a query error."""
        try:
            length = self.user32.GetWindowTextLengthW(hwnd)
            return length if length != 0xFFFFFFFF else -1  # noqa: PLR2004, TRY300
        except Exception:  # noqa: BLE001
            return -1

    def get_window_rect(self, hwnd: int) -> tuple[int, int, int, int] | None:
        """Return outer bounds (left, top, right, bottom) or None."""
        try:
            rect = wintypes.RECT()
            success = self.user32.GetWindowRect(hwnd, byref(rect))
            if success:
                return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:  # noqa: BLE001, S110
            pass
        return None

    def get_client_rect(self, hwnd: int) -> tuple[int, int, int, int] | None:
        """Return client bounds without borders or title bar, or None."""
        try:
            rect = wintypes.RECT()
            success = self.user32.GetClientRect(hwnd, byref(rect))
            if success:
                return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:  # noqa: BLE001, S110
            pass
        return None

    def is_window_visible(self, hwnd: int) -> bool:
        """Check visibility, returning False on failure."""
        try:
            return bool(self.user32.IsWindowVisible(hwnd))
        except Exception:  # noqa: BLE001
            return False

    def is_window_enabled(self, hwnd: int) -> bool:
        """Check whether the window is enabled, returning False on failure."""
        try:
            return bool(self.user32.IsWindowEnabled(hwnd))
        except Exception:  # noqa: BLE001
            return False

    def get_window_long(self, hwnd: int, nIndex: int) -> int:  # noqa: N803
        """Return the indexed window value or zero on failure."""
        try:
            info = self.user32.GetWindowLongW(hwnd, nIndex)
            return info if info != 0xFFFFFFFF else 0  # noqa: PLR2004, TRY300
        except Exception:  # noqa: BLE001
            return 0

    def get_window_thread_process_id(self, hwnd: int) -> tuple[int, int] | None:
        """Return the thread and process IDs or None on a query error."""
        try:
            process_id = wintypes.DWORD()
            thread_id = self.user32.GetWindowThreadProcessId(
                hwnd, byref(process_id)
            )
            return (thread_id, process_id.value)  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def get_window_ancestor_chain(self, hwnd: int) -> list[tuple[int, str]]:
        """List handles and titles from this window up the parent chain."""
        ancestors = []
        try:
            while hwnd:
                title = self.get_window_text(hwnd)
                ancestors.append((hwnd, title))
                hwnd = self.user32.GetParent(hwnd)
        except Exception:  # noqa: BLE001, S110
            pass
        return ancestors

    def get_window_details(self, hwnd: int) -> dict:
        """Collect window details or return an empty mapping on failure."""
        try:
            rect = self.get_window_rect(hwnd)
            client_rect = self.get_client_rect(hwnd)
            visible = self.is_window_visible(hwnd)
            enabled = self.is_window_enabled(hwnd)
            thread_process_id = self.get_window_thread_process_id(hwnd)
            ancestors = self.get_window_ancestor_chain(hwnd)

            return {  # noqa: TRY300
                "hwnd": hwnd,
                "rect": rect,
                "client_rect": client_rect,
                "visible": visible,
                "enabled": enabled,
                "thread_process_id": thread_process_id,
                "ancestors": ancestors,
            }
        except Exception:  # noqa: BLE001
            return {}

    def get_window_owner(self, hwnd: int) -> int | None:
        """Return the direct owner handle, if any."""
        try:
            owner = self.user32.GetWindow(hwnd, GetWindowCommand.GW_OWNER)
            return owner if owner else None  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def get_root_owner_window(self, hwnd: int) -> int | None:
        """Look for a distinct root owner, including popup heuristics."""
        try:
            if self.is_popup_menu(hwnd):
                # Prefer a likely main window in the popup's process.
                real_owner_info = self.find_real_owner_window(hwnd)
                if real_owner_info:
                    real_owner_hwnd, _, _ = real_owner_info
                    return real_owner_hwnd

            root_owner = self.user32.GetAncestor(
                hwnd, GetAncestorFlags.GA_ROOTOWNER
            )

            # A window can be its own root owner.
            if root_owner == hwnd:
                root = self.user32.GetAncestor(hwnd, GetAncestorFlags.GA_ROOT)
                if root and root != hwnd:
                    return root

                owner = self.get_window_owner(hwnd)
                if owner and owner != hwnd:
                    return owner

                return None

            return root_owner if root_owner else None  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def get_window_style_description(self, hwnd: int) -> str:
        """Describe the recognized window style flags."""
        try:
            style = self.get_window_long(hwnd, WindowLongIndex.GWL_STYLE)
            ex_style = self.get_window_long(hwnd, WindowLongIndex.GWL_EXSTYLE)

            style_parts = []

            if style & WindowStyles.WS_POPUP:
                style_parts.append("Popup")
            if style & WindowStyles.WS_CHILD:
                style_parts.append("Child")
            if style & WindowStyles.WS_VISIBLE:
                style_parts.append("Visible")
            if style & WindowStyles.WS_CAPTION:
                style_parts.append("Caption")

            if ex_style & ExtendedWindowStyles.WS_EX_TOPMOST:
                style_parts.append("TopMost")
            if ex_style & ExtendedWindowStyles.WS_EX_TOOLWINDOW:
                style_parts.append("ToolWindow")
            if ex_style & ExtendedWindowStyles.WS_EX_LAYERED:
                style_parts.append("Layered")

            return " | ".join(style_parts) if style_parts else "None"
        except Exception:  # noqa: BLE001
            return "Unknown"

    def get_enhanced_window_info(self, hwnd: int) -> dict:
        """Add owner information and style descriptions to the details."""
        try:
            basic_info = self.get_window_details(hwnd)

            owner_hwnd = self.get_window_owner(hwnd)
            owner_class = ""
            owner_title = ""
            if owner_hwnd:
                owner_class = self.get_window_class_name(owner_hwnd)
                owner_title = self.get_window_text(owner_hwnd)

            root_owner_hwnd = self.get_root_owner_window(hwnd)
            root_owner_class = ""
            root_owner_title = ""
            if (
                root_owner_hwnd  # noqa: PLR1714
                and root_owner_hwnd != hwnd
                and root_owner_hwnd != owner_hwnd
            ):
                root_owner_class = self.get_window_class_name(root_owner_hwnd)
                root_owner_title = self.get_window_text(root_owner_hwnd)

            style_description = self.get_window_style_description(hwnd)

            enhanced_info = basic_info.copy()
            enhanced_info.update(
                {
                    "owner_hwnd": owner_hwnd,
                    "owner_class": owner_class,
                    "owner_title": owner_title,
                    "root_owner_hwnd": root_owner_hwnd,
                    "root_owner_class": root_owner_class,
                    "root_owner_title": root_owner_title,
                    "style_description": style_description,
                }
            )

            return enhanced_info  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return {}

    def get_process_name(self, process_id: int) -> str:
        """Return the process name or a PID label if unavailable."""
        try:
            process_handle = self.kernel32.OpenProcess(
                ProcessAccess.PROCESS_QUERY_LIMITED_INFORMATION,
                False,  # noqa: FBT003
                process_id,
            )
            if not process_handle:
                return f"PID:{process_id}"

            buffer = create_unicode_buffer(256)
            size = self.psapi.GetModuleBaseNameW(
                process_handle, None, buffer, 256
            )

            self.kernel32.CloseHandle(process_handle)

            if size > 0:
                return buffer.value
            return f"PID:{process_id}"  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return f"PID:{process_id}"

    def find_real_owner_window(self, hwnd: int) -> tuple[int, str, str] | None:  # noqa: C901
        """Estimate the owning window's handle, class and title."""
        try:
            thread_process_info = self.get_window_thread_process_id(hwnd)
            if not thread_process_info:
                return None

            _, process_id = thread_process_info

            windows_in_process = []

            def enum_callback(enum_hwnd, lparam):  # noqa: ANN001, ANN202, ARG001
                try:
                    enum_thread_process_info = (
                        self.get_window_thread_process_id(enum_hwnd)
                    )
                    if enum_thread_process_info:
                        _, enum_process_id = enum_thread_process_info
                        if enum_process_id == process_id:
                            class_name = self.get_window_class_name(enum_hwnd)
                            title = self.get_window_text(enum_hwnd)
                            visible = self.is_window_visible(enum_hwnd)

                            # Ignore hidden, untitled or menu windows.
                            if class_name != "#32768" and visible and title:
                                windows_in_process.append(
                                    (enum_hwnd, class_name, title)
                                )
                except Exception:  # noqa: BLE001, S110
                    pass
                return True

            callback = self.enum_windows_proc_type(enum_callback)
            self.user32.EnumWindows(callback, 0)

            if windows_in_process:
                # Prefer a specific class over a generic container.
                for hwnd_candidate, class_name, title in windows_in_process:
                    if (
                        class_name not in ["Window", "Dialog", "Frame"]
                        and len(class_name) > 3  # noqa: PLR2004
                        and not class_name.startswith("#")
                    ):
                        return (hwnd_candidate, class_name, title)

                # Otherwise use the first visible, titled candidate.
                return windows_in_process[0]

            return None  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def get_comprehensive_window_info(self, hwnd: int) -> dict:
        """Combine window, process, owner and popup source information."""
        try:
            enhanced_info = self.get_enhanced_window_info(hwnd)

            process_name = ""
            if enhanced_info.get("thread_process_id"):
                _, process_id = enhanced_info["thread_process_id"]
                process_name = self.get_process_name(process_id)

            real_owner_info = self.find_real_owner_window(hwnd)
            real_owner_hwnd = None
            real_owner_class = ""
            real_owner_title = ""

            if real_owner_info:
                real_owner_hwnd, real_owner_class, real_owner_title = (
                    real_owner_info
                )

            menu_source_info = {}
            if self.is_popup_menu(hwnd):
                menu_source_info = self.find_menu_source_control(hwnd)

            comprehensive_info = enhanced_info.copy()
            comprehensive_info.update(
                {
                    "process_name": process_name,
                    "real_owner_hwnd": real_owner_hwnd,
                    "real_owner_class": real_owner_class,
                    "real_owner_title": real_owner_title,
                }
            )

            if menu_source_info:
                comprehensive_info.update(menu_source_info)

            return comprehensive_info  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return {}

    def get_foreground_window(self) -> int | None:
        """Return the foreground window handle, if available."""
        try:
            hwnd = self.user32.GetForegroundWindow()
            return hwnd if hwnd else None  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def get_thread_gui_info(self, thread_id: int) -> dict:
        """Read active, focus and related handles for a GUI thread."""
        try:
            gui_info = GUITHREADINFO()
            gui_info.cbSize = ctypes.sizeof(GUITHREADINFO)

            success = self.user32.GetGUIThreadInfo(thread_id, byref(gui_info))
            if success:
                return {
                    "hwnd_active": gui_info.hwndActive,
                    "hwnd_focus": gui_info.hwndFocus,
                    "hwnd_capture": gui_info.hwndCapture,
                    "hwnd_menu_owner": gui_info.hwndMenuOwner,
                    "hwnd_move_size": gui_info.hwndMoveSize,
                    "hwnd_caret": gui_info.hwndCaret,
                }
            return {}  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return {}

    def find_child_window_at_point(
        self, parent_hwnd: int, point: tuple[int, int]
    ) -> int | None:
        """Look for a child at the supplied point, returning None on failure."""
        try:
            screen_point = wintypes.POINT(point[0], point[1])
            # ScreenToClient would be precise; keep screen coordinates here.

            child = self.user32.ChildWindowFromPointEx(
                parent_hwnd,
                screen_point,
                ChildWindowFromPointFlags.CWP_SKIPINVISIBLE,
            )
            if child and child != parent_hwnd:
                return child

            child = self.user32.RealChildWindowFromPoint(
                parent_hwnd, screen_point
            )
            if child and child != parent_hwnd:
                return child

            return None  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return None

    def find_menu_source_control(self, menu_hwnd: int) -> dict:
        """Estimate the source control from focus or nearby geometry."""
        try:
            result: dict[str, int | str | None] = {
                "source_control_hwnd": None,
                "source_control_class": "",
                "source_control_text": "",
                "focus_window_hwnd": None,
                "focus_window_class": "",
                "focus_window_text": "",
                "menu_owner_hwnd": None,
                "menu_owner_class": "",
                "menu_owner_text": "",
            }

            thread_process_info = self.get_window_thread_process_id(menu_hwnd)
            if not thread_process_info:
                return result

            thread_id, process_id = thread_process_info  # noqa: RUF059

            gui_info = self.get_thread_gui_info(thread_id)

            menu_owner_hwnd = gui_info.get("hwnd_menu_owner")
            if menu_owner_hwnd:
                result["menu_owner_hwnd"] = menu_owner_hwnd
                result["menu_owner_class"] = self.get_window_class_name(
                    menu_owner_hwnd
                )
                result["menu_owner_text"] = self.get_window_text(
                    menu_owner_hwnd
                )

            focus_hwnd = gui_info.get("hwnd_focus")
            if focus_hwnd:
                result["focus_window_hwnd"] = focus_hwnd
                result["focus_window_class"] = self.get_window_class_name(
                    focus_hwnd
                )
                result["focus_window_text"] = self.get_window_text(focus_hwnd)

                # A focused non-owner window is likely the source control.
                if focus_hwnd != menu_owner_hwnd:
                    result["source_control_hwnd"] = focus_hwnd
                    result["source_control_class"] = result[
                        "focus_window_class"
                    ]
                    result["source_control_text"] = result["focus_window_text"]

            # Without a distinct focus, use a nearby point as a hint.
            if not result["source_control_hwnd"]:
                menu_rect = self.get_window_rect(menu_hwnd)
                if menu_rect:
                    # Use the nearby context-menu position to find a source.
                    click_x = menu_rect[0] - 10
                    click_y = menu_rect[1] + 10

                    main_window_info = self.find_real_owner_window(menu_hwnd)
                    if main_window_info:
                        main_hwnd, _, _ = main_window_info
                        child_hwnd = self.find_child_window_at_point(
                            main_hwnd, (click_x, click_y)
                        )
                        if child_hwnd:
                            result["source_control_hwnd"] = child_hwnd
                            result["source_control_class"] = (
                                self.get_window_class_name(child_hwnd)
                            )
                            result["source_control_text"] = (
                                self.get_window_text(child_hwnd)
                            )

            return result  # noqa: TRY300
        except Exception:  # noqa: BLE001
            return {
                "source_control_hwnd": None,
                "source_control_class": "",
                "source_control_text": "",
                "focus_window_hwnd": None,
                "focus_window_class": "",
                "focus_window_text": "",
                "menu_owner_hwnd": None,
                "menu_owner_class": "",
                "menu_owner_text": "",
            }
