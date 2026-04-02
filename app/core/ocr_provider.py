from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from app.core.models import OCRResult, OcrSettings
from app.core.screen_capture import CapturedImage


def clean_ocr_text(raw_text: str) -> OCRResult:
    raw_text = raw_text or ""
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned_lines = [line.strip() for line in normalized.split("\n")]
    cleaned_lines = [line for line in cleaned_lines if line]
    cleaned_text = "\n".join(cleaned_lines).strip()
    return OCRResult(
        raw_text=raw_text,
        cleaned_text=cleaned_text,
        lines=cleaned_lines,
    )


class OCRProvider(ABC):
    def __init__(self, settings: OcrSettings) -> None:
        self.settings = settings
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def recognize(self, image: CapturedImage) -> OCRResult:
        raise NotImplementedError


class FakeOCRProvider(OCRProvider):
    def __init__(self, settings: OcrSettings) -> None:
        super().__init__(settings)
        self._call_count = 0
        self._samples = [
            "\u7cfb\u7edf\u6d88\u606f\uff1a\u6b22\u8fce\u6765\u5230\u6e38\u620f\u4e16\u754c\n"
            "\u4e16\u754c\u9891\u9053\uff1a\u4eca\u665a\u516b\u70b9\u5f00\u56e2\n"
            "\u961f\u4f0d\u9891\u9053\uff1a\u51c6\u5907\u96c6\u5408",
            "\u4e16\u754c\u9891\u9053\uff1a\u4eca\u665a\u516b\u70b9\u5f00\u56e2\n"
            "\u5e2e\u4f1a\u9891\u9053\uff1a@\u6211\u7684\u6635\u79f0 \u901f\u5ea6\u6765\u4e3b\u57ce\u96c6\u5408\n"
            "\u961f\u4f0d\u9891\u9053\uff1a\u51c6\u5907\u96c6\u5408",
            "\u79c1\u804a\uff1a\u5e2e\u4e3b \u5728\u5417\n"
            "\u5e2e\u4f1a\u9891\u9053\uff1a\uff20\u6211\u7684\u6635\u79f0 \u8bb0\u5f97\u62a5\u540d\u6d3b\u52a8\n"
            "\u7cfb\u7edf\u6d88\u606f\uff1a\u5956\u52b1\u5df2\u53d1\u653e",
            "\u4e16\u754c\u9891\u9053\uff1a\u6211\u7684\u6635\u79f0\uff0c\u770b\u5230\u6d88\u606f\u56de\u4e00\u4e0b\n"
            "\u7cfb\u7edf\u6d88\u606f\uff1a\u5929\u6c14\u6674\u6717\n"
            "\u961f\u4f0d\u9891\u9053\uff1a\u526f\u672c\u51c6\u5907\u4e2d",
        ]

    def recognize(self, image: CapturedImage) -> OCRResult:
        sample = self._samples[self._call_count % len(self._samples)]
        self._call_count += 1
        self.logger.info(
            "Fake OCR returned sample text, call=%s, region=%sx%s",
            self._call_count,
            image.width,
            image.height,
        )
        return clean_ocr_text(sample)


class PaddleOCRProvider(OCRProvider):
    def __init__(self, settings: OcrSettings) -> None:
        super().__init__(settings)
        self._engine = None

    def _ensure_engine(self) -> None:
        if self._engine is not None:
            return

        try:
            from paddleocr import PaddleOCR  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "PaddleOCR is not installed. Install paddleocr before using provider='paddle'."
            ) from exc

        self._engine = PaddleOCR(
            use_angle_cls=self.settings.use_angle_cls,
            lang=self.settings.language,
            show_log=False,
        )

    def recognize(self, image: CapturedImage) -> OCRResult:
        self._ensure_engine()

        try:
            import numpy as np
        except ImportError as exc:
            raise RuntimeError("PaddleOCRProvider requires numpy.") from exc

        array = np.frombuffer(image.raw.rgb, dtype=np.uint8).reshape(
            image.height, image.width, 3
        )
        result = self._engine.ocr(array, cls=self.settings.use_angle_cls)

        lines: list[str] = []
        if result:
            for block in result:
                if not block:
                    continue
                for entry in block:
                    if len(entry) >= 2 and entry[1]:
                        text = str(entry[1][0]).strip()
                        if text:
                            lines.append(text)

        raw_text = "\n".join(lines)
        self.logger.info("Paddle OCR finished with %s lines", len(lines))
        return clean_ocr_text(raw_text)


def create_ocr_provider(settings: OcrSettings) -> OCRProvider:
    provider_name = settings.provider.strip().lower()
    if provider_name == "paddle":
        return PaddleOCRProvider(settings)
    return FakeOCRProvider(settings)
