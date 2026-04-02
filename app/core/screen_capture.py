from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mss
import mss.tools

from app.core.models import ChatRegion


@dataclass(slots=True)
class CapturedImage:
    left: int
    top: int
    width: int
    height: int
    rgb: bytes
    bgra: bytes
    raw: Any


class ScreenCapture:
    def __init__(self) -> None:
        self.logger = logging.getLogger(__name__)

    def capture_region(self, region: ChatRegion) -> CapturedImage:
        monitor = {
            "left": region.left,
            "top": region.top,
            "width": region.width,
            "height": region.height,
        }

        try:
            with mss.mss() as screenshotter:
                shot = screenshotter.grab(monitor)
        except Exception as exc:
            self.logger.exception("聊天区域截图失败: %s", monitor)
            raise RuntimeError("聊天区域截图失败") from exc

        self.logger.info(
            "截图完成: left=%s top=%s width=%s height=%s",
            region.left,
            region.top,
            region.width,
            region.height,
        )
        return CapturedImage(
            left=region.left,
            top=region.top,
            width=region.width,
            height=region.height,
            rgb=shot.rgb,
            bgra=shot.bgra,
            raw=shot,
        )

    def save_debug_image(self, image: CapturedImage, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            mss.tools.to_png(image.rgb, (image.width, image.height), output=str(output_path))
        except Exception as exc:
            self.logger.exception("保存调试截图失败: %s", output_path)
            raise RuntimeError(f"保存调试截图失败: {output_path}") from exc

        self.logger.info("调试截图已保存: %s", output_path)
        return output_path
