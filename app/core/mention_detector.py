from __future__ import annotations

import logging
import re

from app.core.models import MentionResult


class MentionDetector:
    def __init__(self) -> None:
        self.logger = logging.getLogger(__name__)

    def detect(self, lines: list[str], nicknames: list[str]) -> MentionResult:
        normalized_nicknames = [nickname.strip() for nickname in nicknames if nickname.strip()]
        if not lines or not normalized_nicknames:
            return MentionResult(matched=False)

        for line in reversed(lines):
            normalized_line = line.strip()
            if not normalized_line:
                continue

            for nickname in normalized_nicknames:
                if self._line_matches(normalized_line, nickname):
                    self.logger.info("检测到 @我 消息: nickname=%s line=%s", nickname, normalized_line)
                    return MentionResult(
                        matched=True,
                        trigger_line=normalized_line,
                        matched_nickname=nickname,
                    )

        return MentionResult(matched=False)

    def _line_matches(self, line: str, nickname: str) -> bool:
        escaped = re.escape(nickname)
        patterns = [
            rf"[@＠]\s*{escaped}\b",
            rf"\b{escaped}\b.*[吗呢呀啊\?？!！,，:]?",
            rf"[喊叫叫到找]\s*{escaped}",
        ]

        return any(re.search(pattern, line, flags=re.IGNORECASE) for pattern in patterns) or nickname in line
