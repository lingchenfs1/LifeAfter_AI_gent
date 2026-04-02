from __future__ import annotations

import logging
from dataclasses import dataclass

import win32gui


@dataclass(slots=True)
class WindowInfo:
    hwnd: int
    title: str


class WindowManager:
    def __init__(self) -> None:
        self.logger = logging.getLogger(__name__)

    def list_visible_windows(self) -> list[WindowInfo]:
        windows: list[WindowInfo] = []

        def enum_handler(hwnd: int, _: int) -> None:
            if not self.is_window_valid(hwnd):
                return

            title = win32gui.GetWindowText(hwnd).strip()
            if not title:
                return

            windows.append(WindowInfo(hwnd=hwnd, title=title))

        try:
            win32gui.EnumWindows(enum_handler, 0)
        except Exception:
            self.logger.exception(
                "\u679a\u4e3e\u7cfb\u7edf\u7a97\u53e3\u5931\u8d25"
            )
            return []

        windows.sort(key=lambda item: item.title.lower())
        self.logger.info(
            "\u5df2\u679a\u4e3e\u5230 %s \u4e2a\u53ef\u89c1\u7a97\u53e3",
            len(windows),
        )
        return windows

    def find_window_by_title(self, title_keyword: str) -> WindowInfo | None:
        normalized_keyword = title_keyword.strip().lower()
        if not normalized_keyword:
            return None

        for window in self.list_visible_windows():
            if normalized_keyword in window.title.lower():
                return window
        return None

    def is_window_valid(self, hwnd: int) -> bool:
        try:
            return bool(hwnd) and win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd)
        except Exception:
            self.logger.exception(
                "\u6821\u9a8c\u7a97\u53e3\u6709\u6548\u6027\u5931\u8d25: hwnd=%s",
                hwnd,
            )
            return False
