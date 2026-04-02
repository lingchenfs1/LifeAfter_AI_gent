from __future__ import annotations

import hashlib
import logging
import threading
from collections import deque
from datetime import datetime

from PySide6.QtCore import QThread, Signal

from app.core.chat_extractor import ChatExtractor
from app.core.mention_detector import MentionDetector
from app.core.models import AppConfig, ChatExtractionResult, MentionResult, MonitorUpdate
from app.core.ocr_provider import OCRProvider, create_ocr_provider
from app.core.screen_capture import ScreenCapture


class RecentMessageCache:
    def __init__(self, max_size: int) -> None:
        self.max_size = max(1, max_size)
        self._hash_queue: deque[str] = deque()
        self._hash_set: set[str] = set()

    def add_if_new(self, message: str) -> bool:
        digest = hashlib.sha256(message.encode("utf-8")).hexdigest()
        if digest in self._hash_set:
            return False

        self._hash_queue.append(digest)
        self._hash_set.add(digest)
        while len(self._hash_queue) > self.max_size:
            removed = self._hash_queue.popleft()
            self._hash_set.discard(removed)
        return True


class MonitorService:
    def __init__(
        self,
        config: AppConfig,
        screen_capture: ScreenCapture | None = None,
        ocr_provider: OCRProvider | None = None,
        mention_detector: MentionDetector | None = None,
        chat_extractor: ChatExtractor | None = None,
    ) -> None:
        self.logger = logging.getLogger(__name__)
        self.config = config
        self.screen_capture = screen_capture or ScreenCapture()
        self.ocr_provider = ocr_provider or create_ocr_provider(config.ocr)
        self.mention_detector = mention_detector or MentionDetector()
        self.chat_extractor = chat_extractor or ChatExtractor()
        self.recent_cache = RecentMessageCache(config.app.recent_message_cache_size)

    def scan_once(self) -> MonitorUpdate:
        image = self.screen_capture.capture_region(self.config.chat_region)
        ocr_result = self.ocr_provider.recognize(image)
        mention_result = self.mention_detector.detect(
            ocr_result.lines,
            self.config.identity.nicknames,
        )
        extraction_result = self.chat_extractor.extract(
            ocr_result.lines,
            mention_result,
            self.config.app.max_context_lines,
        )

        is_duplicate = False
        status_message = (
            f"\u5b8c\u6210 OCR \u626b\u63cf\uff0c\u5171\u8bc6\u522b\u5230 {len(ocr_result.lines)} \u884c\u6587\u672c"
        )

        if mention_result.matched and extraction_result.trigger_message:
            is_new = self.recent_cache.add_if_new(extraction_result.trigger_message)
            if is_new:
                status_message = (
                    "\u68c0\u6d4b\u5230\u65b0\u7684 @\u6211 \u6d88\u606f\uff0c"
                    f"\u5339\u914d\u6635\u79f0\uff1a{mention_result.matched_nickname}"
                )
            else:
                is_duplicate = True
                status_message = (
                    "\u68c0\u6d4b\u5230\u91cd\u590d\u89e6\u53d1\u6d88\u606f\uff0c\u5df2\u5ffd\u7565"
                )
                extraction_result = ChatExtractionResult(
                    trigger_message=None,
                    context_lines=extraction_result.context_lines,
                )
                mention_result = MentionResult(
                    matched=False,
                    trigger_line=None,
                    matched_nickname=mention_result.matched_nickname,
                )

        return MonitorUpdate(
            ocr_result=ocr_result,
            mention_result=mention_result,
            extraction_result=extraction_result,
            last_scan_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            status_message=status_message,
            is_duplicate=is_duplicate,
        )


class MonitorThread(QThread):
    scan_result = Signal(object)
    scan_error = Signal(str)
    status_changed = Signal(str)

    def __init__(self, monitor_service: MonitorService) -> None:
        super().__init__()
        self.logger = logging.getLogger(__name__)
        self.monitor_service = monitor_service
        self._stop_event = threading.Event()

    def run(self) -> None:
        self.logger.info("\u540e\u53f0\u76d1\u63a7\u7ebf\u7a0b\u5df2\u542f\u52a8")
        self.status_changed.emit("\u540e\u53f0\u76d1\u63a7\u7ebf\u7a0b\u5df2\u542f\u52a8")
        interval = max(0.2, float(self.monitor_service.config.app.scan_interval_sec))

        while not self._stop_event.is_set():
            try:
                update = self.monitor_service.scan_once()
                self.scan_result.emit(update)
            except Exception as exc:
                self.logger.exception("\u540e\u53f0\u626b\u63cf\u5931\u8d25")
                self.scan_error.emit(str(exc))

            if self._stop_event.wait(interval):
                break

        self.logger.info("\u540e\u53f0\u76d1\u63a7\u7ebf\u7a0b\u5df2\u505c\u6b62")
        self.status_changed.emit("\u540e\u53f0\u76d1\u63a7\u7ebf\u7a0b\u5df2\u505c\u6b62")

    def stop(self) -> None:
        self.logger.info("\u6536\u5230\u540e\u53f0\u76d1\u63a7\u505c\u6b62\u8bf7\u6c42")
        self._stop_event.set()
        self.wait(3000)
