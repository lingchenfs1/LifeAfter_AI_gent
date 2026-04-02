from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.gui.main_window import MainWindow
from app.utils.config_loader import ConfigLoader
from app.utils.logger import setup_logging


def main() -> int:
    project_root = Path(__file__).resolve().parent
    config_path = project_root / "config" / "config.example.yaml"

    setup_logging(project_root)
    config_loader = ConfigLoader(config_path)
    app_config = config_loader.load()

    qt_app = QApplication(sys.argv)
    window = MainWindow(
        config=app_config,
        config_loader=config_loader,
        project_root=project_root,
    )
    window.show()
    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
