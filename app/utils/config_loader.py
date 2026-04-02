from __future__ import annotations

import logging
from pathlib import Path

import yaml

from app.core.models import AppConfig


class ConfigLoader:
    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path
        self.logger = logging.getLogger(__name__)

    def load(self) -> AppConfig:
        if not self.config_path.exists():
            self.logger.warning(
                "\u914d\u7f6e\u6587\u4ef6\u4e0d\u5b58\u5728\uff0c\u4f7f\u7528\u9ed8\u8ba4\u914d\u7f6e: %s",
                self.config_path,
            )
            config = AppConfig()
            self.save(config)
            return config

        try:
            raw_data = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
            config = AppConfig.from_dict(raw_data)
            self.logger.info(
                "\u914d\u7f6e\u52a0\u8f7d\u6210\u529f: %s",
                self.config_path,
            )
            return config
        except Exception:
            self.logger.exception(
                "\u914d\u7f6e\u52a0\u8f7d\u5931\u8d25\uff0c\u56de\u9000\u5230\u9ed8\u8ba4\u914d\u7f6e: %s",
                self.config_path,
            )
            return AppConfig()

    def save(self, config: AppConfig) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.config_path.open("w", encoding="utf-8") as file:
                yaml.safe_dump(
                    config.to_dict(),
                    file,
                    allow_unicode=True,
                    sort_keys=False,
                )
            self.logger.info(
                "\u914d\u7f6e\u4fdd\u5b58\u6210\u529f: %s",
                self.config_path,
            )
        except Exception as exc:
            self.logger.exception(
                "\u914d\u7f6e\u4fdd\u5b58\u5931\u8d25: %s",
                self.config_path,
            )
            raise RuntimeError(f"Save config failed: {self.config_path}") from exc
