"""Merges the Windows title bar into the window's own top bar, as FrameGrabber and VideoTrimmer do.

The window keeps its native frame styles, so resizing, Aero snap, the shadow, minimize and maximize animations,
and the system menu stay Windows' own. On top of that this removes the native caption by claiming the whole window
as client area, answers hit tests for the resize edges and the empty parts of the top bar, reports the maximize
button as HTMAXBUTTON so Windows 11 shows snap layouts over it, and colors the border and corners to match the theme.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QAbstractButton, QPushButton, QWidget

from .widgets import set_prop

WM_NCCALCSIZE = 0x0083
WM_NCHITTEST = 0x0084
WM_NCMOUSEMOVE = 0x00A0
WM_NCLBUTTONDOWN = 0x00A1
WM_NCLBUTTONUP = 0x00A2
WM_NCLBUTTONDBLCLK = 0x00A3
WM_NCRBUTTONDOWN = 0x00A4
WM_NCRBUTTONUP = 0x00A5
WM_NCMOUSELEAVE = 0x02A2
WM_SYSCOMMAND = 0x0112

HTCLIENT, HTCAPTION, HTMAXBUTTON = 1, 2, 9
HTLEFT, HTRIGHT, HTTOP, HTTOPLEFT, HTTOPRIGHT, HTBOTTOM, HTBOTTOMLEFT, HTBOTTOMRIGHT = 10, 11, 12, 13, 14, 15, 16, 17

GWL_STYLE = -16
WS_CAPTION, WS_THICKFRAME, WS_SYSMENU = 0x00C00000, 0x00040000, 0x00080000
WS_MINIMIZEBOX, WS_MAXIMIZEBOX = 0x00020000, 0x00010000
SWP_FLAGS = 0x0020 | 0x0002 | 0x0001 | 0x0004 | 0x0010  # FRAMECHANGED, NOMOVE, NOSIZE, NOZORDER, NOACTIVATE

SC_SIZE, SC_MOVE, SC_MINIMIZE, SC_MAXIMIZE, SC_CLOSE, SC_RESTORE = 0xF000, 0xF010, 0xF020, 0xF030, 0xF060, 0xF120
MF_GRAYED, TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x0001, 0x0002, 0x0100

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWCP_ROUND = 2

RESIZE_BORDER = 6  # Logical pixels of resize grip along each edge.


class MARGINS(ctypes.Structure):
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)]


class NCCALCSIZE_PARAMS(ctypes.Structure):
    _fields_ = [("rgrc", wintypes.RECT * 3), ("lppos", ctypes.c_void_p)]


def _point(lparam: int) -> tuple[int, int]:
    """A mouse message's place on screen, negative on a monitor left of or above the main one."""
    return ctypes.c_short(lparam & 0xFFFF).value, ctypes.c_short(lparam >> 16 & 0xFFFF).value


def supported() -> bool:
    return sys.platform == "win32"


class WindowChrome:
    """Native frame behavior for a window with Qt.FramelessWindowHint and its own title bar.

    All of `title_bar` drags the window except its buttons. Anything below it, such as a row of menus, does not.
    """

    def __init__(self, window: QWidget, title_bar: QWidget, maximize: QPushButton):
        self.window = window
        self.title_bar = title_bar
        self.maximize = maximize
        self._pressed = False
        self.hwnd = 0
        if supported():
            self.user32 = ctypes.windll.user32
            self.dwm = ctypes.windll.dwmapi
            self.user32.GetSystemMenu.restype = wintypes.HMENU
            self.user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
            self.user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
            self.user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
            self.user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]

    def install(self) -> None:
        """Restore the frame styles Qt removes from frameless windows. Call once the window has a handle."""
        if not supported():
            return
        self.hwnd = int(self.window.winId())
        hwnd = wintypes.HWND(self.hwnd)
        style = self.user32.GetWindowLongPtrW(hwnd, GWL_STYLE)
        self.user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style | WS_CAPTION | WS_THICKFRAME | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX)
        # A one-pixel sliver of DWM frame keeps the native shadow.
        margins = MARGINS(0, 0, 1, 0)
        self.dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        corner = ctypes.c_int(DWMWCP_ROUND)
        self.dwm.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(corner), ctypes.sizeof(corner))
        self.user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_FLAGS)

    def recolor(self, dark: bool, border: str) -> None:
        if not self.hwnd:
            return
        hwnd = wintypes.HWND(self.hwnd)
        flag = ctypes.c_int(1 if dark else 0)
        self.dwm.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(flag), ctypes.sizeof(flag))
        value = int(border.lstrip("#"), 16)
        colorref = ctypes.c_uint(((value & 0xFF) << 16) | (value & 0xFF00) | ((value >> 16) & 0xFF))
        self.dwm.DwmSetWindowAttribute(hwnd, DWMWA_BORDER_COLOR, ctypes.byref(colorref), ctypes.sizeof(colorref))

    def toggle_maximized(self) -> None:
        if self.window.isMaximized():
            self.window.showNormal()
        else:
            self.window.showMaximized()

    # ---------------------------------------------------------------- messages

    def handle(self, event_type: object, message: object) -> tuple[bool, int] | None:
        """Answer one native message, or return None to let Qt handle it."""
        if not self.hwnd or bytes(event_type) != b"windows_generic_MSG":
            return None
        msg = wintypes.MSG.from_address(int(message))
        kind = msg.message
        if kind == WM_NCCALCSIZE and msg.wParam:
            if self.user32.IsZoomed(msg.hWnd):
                # A maximized window hangs past the screen by its frame; keep the content on screen.
                params = NCCALCSIZE_PARAMS.from_address(msg.lParam)
                dpi = self.user32.GetDpiForWindow(msg.hWnd) or 96
                frame = self.user32.GetSystemMetricsForDpi(32, dpi) + self.user32.GetSystemMetricsForDpi(92, dpi)
                rect = params.rgrc[0]
                rect.left += frame
                rect.top += frame
                rect.right -= frame
                rect.bottom -= frame
            return True, 0
        if kind == WM_NCHITTEST:
            result = self._hit_test(msg)
            self._hover(result == HTMAXBUTTON and ("pressed" if self._pressed else "true"))
            return True, result
        if kind == WM_NCMOUSELEAVE:
            self._pressed = False
            self._hover(False)
            return None
        if kind in (WM_NCLBUTTONDOWN, WM_NCLBUTTONDBLCLK) and msg.wParam == HTMAXBUTTON:
            # Handled here, or Windows would draw and track its own old-style button.
            self._pressed = True
            self._hover("pressed")
            return True, 0
        if kind == WM_NCLBUTTONUP and msg.wParam == HTMAXBUTTON:
            if self._pressed:
                self.toggle_maximized()
            self._pressed = False
            self._hover(False)
            return True, 0
        if kind in (WM_NCRBUTTONDOWN, WM_NCRBUTTONUP) and msg.wParam == HTCAPTION:
            # Windows opens the system menu here only over a caption it draws itself.
            if kind == WM_NCRBUTTONUP:
                self._show_system_menu(*_point(msg.lParam))
            return True, 0
        return None

    def _show_system_menu(self, x: int, y: int) -> None:
        user32, hwnd = self.user32, wintypes.HWND(self.hwnd)
        menu = wintypes.HMENU(user32.GetSystemMenu(hwnd, False))
        maximized = self.window.isMaximized()
        for command, usable in {
            SC_RESTORE: maximized, SC_MOVE: not maximized, SC_SIZE: not maximized,
            SC_MINIMIZE: True, SC_MAXIMIZE: not maximized, SC_CLOSE: True,
        }.items():
            user32.EnableMenuItem(menu, command, 0 if usable else MF_GRAYED)
        user32.SetMenuDefaultItem(menu, SC_RESTORE if maximized else SC_MAXIMIZE, False)
        command = user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, x, y, 0, hwnd, None)
        if command:
            user32.PostMessageW(hwnd, WM_SYSCOMMAND, wintypes.WPARAM(command), wintypes.LPARAM(0))

    def _hover(self, state: object) -> None:
        set_prop(self.maximize, "hover", state or None)

    def _hit_test(self, msg: wintypes.MSG) -> int:
        window = self.window
        # The message's own point, in physical pixels, rather than wherever the pointer is by now.
        point = wintypes.POINT(*_point(msg.lParam))
        self.user32.ScreenToClient(wintypes.HWND(self.hwnd), ctypes.byref(point))
        ratio = window.devicePixelRatioF()
        pos = QPoint(int(point.x // ratio), int(point.y // ratio))
        x, y, w, h = pos.x(), pos.y(), window.width(), window.height()
        if not window.isMaximized() and not window.isFullScreen():
            edge = RESIZE_BORDER
            left, right, top, bottom = x < edge, x >= w - edge, y < edge, y >= h - edge
            if top and left:
                return HTTOPLEFT
            if top and right:
                return HTTOPRIGHT
            if bottom and left:
                return HTBOTTOMLEFT
            if bottom and right:
                return HTBOTTOMRIGHT
            if left:
                return HTLEFT
            if right:
                return HTRIGHT
            if top:
                return HTTOP
            if bottom:
                return HTBOTTOM
        if self.maximize.isVisible() and self.maximize.rect().contains(self.maximize.mapFrom(window, pos)):
            return HTMAXBUTTON
        bar_pos = self.title_bar.mapFrom(window, pos)
        if self.title_bar.rect().contains(bar_pos):
            if not isinstance(self.title_bar.childAt(bar_pos), QAbstractButton):
                return HTCAPTION
        return HTCLIENT

