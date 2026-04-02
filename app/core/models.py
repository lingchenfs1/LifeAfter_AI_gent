from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class AppStatus(str, Enum):
    NOT_STARTED = "\u672a\u542f\u52a8"
    READY = "\u5c31\u7eea"
    MONITORING = "\u76d1\u63a7\u4e2d"
    PAUSED = "\u5df2\u6682\u505c"


@dataclass(slots=True)
class ChatRegion:
    left: int = 100
    top: int = 100
    width: int = 600
    height: int = 300


@dataclass(slots=True)
class AppSettings:
    scan_interval_sec: float = 1.0
    cooldown_sec: int = 10
    recent_message_cache_size: int = 100
    max_context_lines: int = 8


@dataclass(slots=True)
class GameSettings:
    window_title_keyword: str = ""
    chat_hotkey: str = "enter"
    send_hotkey: str = "enter"


@dataclass(slots=True)
class IdentitySettings:
    nicknames: list[str] = field(
        default_factory=lambda: ["\u6211\u7684\u6635\u79f0", "\u5e2e\u4e3b"]
    )


@dataclass(slots=True)
class ClawbotSettings:
    enabled: bool = False
    base_url: str = "http://127.0.0.1:3000"
    api_key: str = ""
    model: str = "default"


@dataclass(slots=True)
class OcrSettings:
    provider: str = "fake"
    language: str = "ch"
    use_angle_cls: bool = True


@dataclass(slots=True)
class OCRResult:
    raw_text: str
    cleaned_text: str
    lines: list[str]


@dataclass(slots=True)
class MentionResult:
    matched: bool
    trigger_line: str | None = None
    matched_nickname: str | None = None


@dataclass(slots=True)
class ChatExtractionResult:
    trigger_message: str | None
    context_lines: list[str] = field(default_factory=list)


@dataclass(slots=True)
class MonitorUpdate:
    ocr_result: OCRResult
    mention_result: MentionResult
    extraction_result: ChatExtractionResult
    last_scan_time: str
    status_message: str
    is_duplicate: bool = False


@dataclass(slots=True)
class AppConfig:
    app: AppSettings = field(default_factory=AppSettings)
    game: GameSettings = field(default_factory=GameSettings)
    chat_region: ChatRegion = field(default_factory=ChatRegion)
    identity: IdentitySettings = field(default_factory=IdentitySettings)
    clawbot: ClawbotSettings = field(default_factory=ClawbotSettings)
    ocr: OcrSettings = field(default_factory=OcrSettings)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "AppConfig":
        if not isinstance(data, dict):
            return cls()

        return cls(
            app=AppSettings(**_safe_section(data, "app", AppSettings())),
            game=GameSettings(**_safe_section(data, "game", GameSettings())),
            chat_region=ChatRegion(**_safe_section(data, "chat_region", ChatRegion())),
            identity=IdentitySettings(
                **_safe_section(data, "identity", IdentitySettings())
            ),
            clawbot=ClawbotSettings(
                **_safe_section(data, "clawbot", ClawbotSettings())
            ),
            ocr=OcrSettings(**_safe_section(data, "ocr", OcrSettings())),
        )


def _safe_section(
    raw_data: dict[str, Any], section_name: str, default_obj: Any
) -> dict[str, Any]:
    default_values = asdict(default_obj)
    section = raw_data.get(section_name, {})
    if not isinstance(section, dict):
        return default_values

    merged = default_values.copy()
    merged.update({key: value for key, value in section.items() if key in merged})
    return merged
