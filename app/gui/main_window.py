from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QTextCursor
from PySide6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.models import AppConfig, AppStatus, ChatRegion, MonitorUpdate
from app.core.monitor_service import MonitorService, MonitorThread
from app.core.window_manager import WindowInfo, WindowManager
from app.utils.config_loader import ConfigLoader


class QtLogHandler(logging.Handler):
    def __init__(self, target_widget: QPlainTextEdit) -> None:
        super().__init__()
        self.target_widget = target_widget
        self.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")
        )

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = self.format(record)
            self.target_widget.appendPlainText(message)
            cursor = self.target_widget.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.target_widget.setTextCursor(cursor)
        except Exception:
            pass


class MainWindow(QMainWindow):
    def __init__(
        self,
        config: AppConfig,
        config_loader: ConfigLoader,
        project_root: Path,
    ) -> None:
        super().__init__()
        self.logger = logging.getLogger(__name__)
        self.config = config
        self.config_loader = config_loader
        self.project_root = project_root
        self.window_manager = WindowManager()
        self.monitor_service = MonitorService(config=self.config)
        self.monitor_thread: MonitorThread | None = None
        self.current_status = AppStatus.NOT_STARTED
        self.selected_window: WindowInfo | None = None
        self.windows_cache: list[WindowInfo] = []

        self.setWindowTitle("game_reply_assistant - \u7b2c\u4e8c\u9636\u6bb5")
        self.resize(1100, 860)

        self._build_ui()
        self._attach_log_handler()
        self._load_config_to_form()
        self.refresh_window_list()
        self.set_status(AppStatus.READY)
        self._set_status_hint(
            "\u7a0b\u5e8f\u5df2\u5c31\u7eea\uff0c\u7b49\u5f85\u6d4b\u8bd5 OCR \u6216\u5f00\u59cb\u76d1\u63a7\u3002"
        )

    def _build_ui(self) -> None:
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout()
        root_layout.setSpacing(12)
        central_widget.setLayout(root_layout)

        status_group = QGroupBox("\u5f53\u524d\u4fe1\u606f")
        status_layout = QGridLayout()
        status_group.setLayout(status_layout)

        self.status_value_label = QLabel(AppStatus.NOT_STARTED.value)
        self.target_window_value_label = QLabel("\u672a\u9009\u62e9\u7a97\u53e3")
        self.chat_region_value_label = QLabel("")
        self.last_scan_time_value_label = QLabel("\u5c1a\u672a\u626b\u63cf")
        self.last_status_hint_label = QLabel("\u5c1a\u65e0\u72b6\u6001\u66f4\u65b0")

        status_layout.addWidget(QLabel("\u5f53\u524d\u72b6\u6001\uff1a"), 0, 0)
        status_layout.addWidget(self.status_value_label, 0, 1)
        status_layout.addWidget(QLabel("\u76ee\u6807\u7a97\u53e3\uff1a"), 1, 0)
        status_layout.addWidget(self.target_window_value_label, 1, 1)
        status_layout.addWidget(QLabel("\u804a\u5929\u6846\u533a\u57df\uff1a"), 2, 0)
        status_layout.addWidget(self.chat_region_value_label, 2, 1)
        status_layout.addWidget(QLabel("\u6700\u8fd1\u626b\u63cf\u65f6\u95f4\uff1a"), 3, 0)
        status_layout.addWidget(self.last_scan_time_value_label, 3, 1)
        status_layout.addWidget(QLabel("\u6700\u8fd1\u72b6\u6001\u63d0\u793a\uff1a"), 4, 0)
        status_layout.addWidget(self.last_status_hint_label, 4, 1)

        root_layout.addWidget(status_group)

        body_layout = QHBoxLayout()
        body_layout.setSpacing(12)
        root_layout.addLayout(body_layout)

        window_group = QGroupBox("\u7a97\u53e3\u5217\u8868")
        window_layout = QVBoxLayout()
        window_group.setLayout(window_layout)

        self.window_list_widget = QListWidget()
        self.window_list_widget.itemSelectionChanged.connect(
            self._on_window_selection_changed
        )
        window_layout.addWidget(self.window_list_widget)

        window_button_layout = QHBoxLayout()
        self.select_window_button = QPushButton("\u9009\u62e9\u7a97\u53e3")
        self.refresh_windows_button = QPushButton("\u5237\u65b0\u7a97\u53e3\u5217\u8868")
        self.select_window_button.clicked.connect(self.select_target_window)
        self.refresh_windows_button.clicked.connect(self.refresh_window_list)
        window_button_layout.addWidget(self.select_window_button)
        window_button_layout.addWidget(self.refresh_windows_button)
        window_layout.addLayout(window_button_layout)

        body_layout.addWidget(window_group, stretch=2)

        config_group = QGroupBox("\u804a\u5929\u6846\u533a\u57df\u7f16\u8f91")
        config_layout = QVBoxLayout()
        config_group.setLayout(config_layout)

        form_layout = QFormLayout()
        self.left_spinbox = self._create_region_spinbox()
        self.top_spinbox = self._create_region_spinbox()
        self.width_spinbox = self._create_region_spinbox(default_value=600)
        self.height_spinbox = self._create_region_spinbox(default_value=300)

        form_layout.addRow("Left:", self.left_spinbox)
        form_layout.addRow("Top:", self.top_spinbox)
        form_layout.addRow("Width:", self.width_spinbox)
        form_layout.addRow("Height:", self.height_spinbox)
        config_layout.addLayout(form_layout)

        self.save_config_button = QPushButton("\u4fdd\u5b58\u914d\u7f6e")
        self.save_config_button.clicked.connect(self.save_config)
        config_layout.addWidget(self.save_config_button)
        config_layout.addStretch(1)

        body_layout.addWidget(config_group, stretch=1)

        action_group = QGroupBox("\u63a7\u5236\u533a")
        action_layout = QHBoxLayout()
        action_group.setLayout(action_layout)

        self.test_ocr_button = QPushButton("\u6d4b\u8bd5 OCR")
        self.start_button = QPushButton("\u5f00\u59cb\u76d1\u63a7")
        self.pause_button = QPushButton("\u6682\u505c\u76d1\u63a7")
        self.test_ocr_button.clicked.connect(self.test_ocr)
        self.start_button.clicked.connect(self.start_monitoring)
        self.pause_button.clicked.connect(self.pause_monitoring)
        action_layout.addWidget(self.test_ocr_button)
        action_layout.addWidget(self.start_button)
        action_layout.addWidget(self.pause_button)

        root_layout.addWidget(action_group)

        result_layout = QHBoxLayout()
        result_layout.setSpacing(12)
        root_layout.addLayout(result_layout, stretch=1)

        ocr_group = QGroupBox("\u6700\u8fd1\u4e00\u6b21 OCR \u6587\u672c")
        ocr_layout = QVBoxLayout()
        ocr_group.setLayout(ocr_layout)
        self.ocr_result_text_edit = QPlainTextEdit()
        self.ocr_result_text_edit.setReadOnly(True)
        self.ocr_result_text_edit.setPlaceholderText(
            "\u70b9\u51fb\u201c\u6d4b\u8bd5 OCR\u201d\u6216\u5f00\u59cb\u76d1\u63a7\u540e\u663e\u793a\u6700\u65b0\u8bc6\u522b\u6587\u672c\u3002"
        )
        ocr_layout.addWidget(self.ocr_result_text_edit)
        result_layout.addWidget(ocr_group, stretch=2)

        trigger_group = QGroupBox("\u6700\u8fd1\u4e00\u6b21\u89e6\u53d1\u6d88\u606f")
        trigger_layout = QVBoxLayout()
        trigger_group.setLayout(trigger_layout)
        self.trigger_message_text_edit = QPlainTextEdit()
        self.trigger_message_text_edit.setReadOnly(True)
        self.trigger_message_text_edit.setPlaceholderText(
            "\u68c0\u6d4b\u5230 @\u6211 \u6d88\u606f\u540e\u4f1a\u663e\u793a\u5728\u8fd9\u91cc\u3002"
        )
        trigger_layout.addWidget(self.trigger_message_text_edit)
        result_layout.addWidget(trigger_group, stretch=1)

        log_group = QGroupBox("\u65e5\u5fd7 / \u72b6\u6001\u8f93\u51fa")
        log_layout = QVBoxLayout()
        log_group.setLayout(log_layout)

        self.log_text_edit = QPlainTextEdit()
        self.log_text_edit.setReadOnly(True)
        self.log_text_edit.setPlaceholderText(
            "\u8fd0\u884c\u65e5\u5fd7\u4f1a\u663e\u793a\u5728\u8fd9\u91cc\uff0c\u540c\u65f6\u5199\u5165 logs/app.log"
        )
        log_layout.addWidget(self.log_text_edit)

        root_layout.addWidget(log_group, stretch=1)

    def _attach_log_handler(self) -> None:
        handler = QtLogHandler(self.log_text_edit)
        logging.getLogger().addHandler(handler)

    def _create_region_spinbox(self, default_value: int = 100) -> QSpinBox:
        spin_box = QSpinBox()
        spin_box.setRange(0, 10000)
        spin_box.setValue(default_value)
        spin_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        return spin_box

    def _load_config_to_form(self) -> None:
        region = self.config.chat_region
        self.left_spinbox.setValue(region.left)
        self.top_spinbox.setValue(region.top)
        self.width_spinbox.setValue(region.width)
        self.height_spinbox.setValue(region.height)
        self.update_chat_region_display(region)

        keyword = self.config.game.window_title_keyword.strip()
        if keyword:
            self.logger.info(
                "\u5c1d\u8bd5\u6839\u636e\u914d\u7f6e\u5339\u914d\u76ee\u6807\u7a97\u53e3\u5173\u952e\u5b57: %s",
                keyword,
            )

    def _rebuild_monitor_service(self) -> None:
        self.monitor_service = MonitorService(config=self.config)
        self.logger.info(
            "Monitor service rebuilt, provider=%s, scan_interval=%.2fs",
            self.config.ocr.provider,
            self.config.app.scan_interval_sec,
        )

    def refresh_window_list(self) -> None:
        self.window_list_widget.clear()
        self.windows_cache = self.window_manager.list_visible_windows()

        if not self.windows_cache:
            self.window_list_widget.addItem("\u672a\u627e\u5230\u53ef\u89c1\u7a97\u53e3")
            self.window_list_widget.setEnabled(False)
            self._set_status_hint(
                "\u5f53\u524d\u6ca1\u6709\u53ef\u4f9b\u9009\u62e9\u7684\u7a97\u53e3\uff0c\u8bf7\u7a0d\u540e\u5237\u65b0\u3002"
            )
            self.logger.warning(
                "\u5f53\u524d\u6ca1\u6709\u53ef\u4f9b\u9009\u62e9\u7684\u53ef\u89c1\u7a97\u53e3"
            )
            return

        self.window_list_widget.setEnabled(True)
        saved_keyword = self.config.game.window_title_keyword.strip().lower()

        matched_row = -1
        for index, window in enumerate(self.windows_cache):
            item = QListWidgetItem(window.title)
            item.setData(Qt.ItemDataRole.UserRole, window.hwnd)
            self.window_list_widget.addItem(item)
            if saved_keyword and saved_keyword in window.title.lower():
                matched_row = index

        if matched_row >= 0:
            self.window_list_widget.setCurrentRow(matched_row)
            self.logger.info(
                "\u5df2\u6839\u636e\u914d\u7f6e\u5173\u952e\u5b57\u5b9a\u4f4d\u7a97\u53e3: %s",
                self.windows_cache[matched_row].title,
            )
        else:
            self.logger.info(
                "\u7a97\u53e3\u5217\u8868\u5237\u65b0\u5b8c\u6210\uff0c\u8bf7\u624b\u52a8\u9009\u62e9\u76ee\u6807\u7a97\u53e3"
            )

    def select_target_window(self) -> None:
        current_item = self.window_list_widget.currentItem()
        if current_item is None or not self.window_list_widget.isEnabled():
            QMessageBox.warning(
                self,
                "\u672a\u9009\u62e9\u7a97\u53e3",
                "\u8bf7\u5148\u4ece\u7a97\u53e3\u5217\u8868\u4e2d\u9009\u62e9\u4e00\u4e2a\u76ee\u6807\u7a97\u53e3\u3002",
            )
            self.logger.warning(
                "\u9009\u62e9\u7a97\u53e3\u5931\u8d25\uff1a\u5f53\u524d\u6ca1\u6709\u9009\u4e2d\u4efb\u4f55\u7a97\u53e3"
            )
            return

        selected_title = current_item.text().strip()
        matched = next(
            (window for window in self.windows_cache if window.title == selected_title),
            None,
        )
        if matched is None:
            QMessageBox.warning(
                self,
                "\u7a97\u53e3\u5931\u6548",
                "\u5f53\u524d\u9009\u4e2d\u7684\u7a97\u53e3\u5df2\u5931\u6548\uff0c\u8bf7\u5237\u65b0\u540e\u91cd\u8bd5\u3002",
            )
            self.logger.warning(
                "\u9009\u62e9\u7a97\u53e3\u5931\u8d25\uff1a\u7a97\u53e3\u7f13\u5b58\u4e2d\u672a\u627e\u5230 %s",
                selected_title,
            )
            return

        if not self.window_manager.is_window_valid(matched.hwnd):
            QMessageBox.warning(
                self,
                "\u7a97\u53e3\u5931\u6548",
                "\u5f53\u524d\u9009\u4e2d\u7684\u7a97\u53e3\u5df2\u4e0d\u53ef\u7528\uff0c\u8bf7\u5237\u65b0\u7a97\u53e3\u5217\u8868\u3002",
            )
            self.logger.warning(
                "\u9009\u62e9\u7a97\u53e3\u5931\u8d25\uff1a\u7a97\u53e3\u65e0\u6548 %s (%s)",
                matched.title,
                matched.hwnd,
            )
            return

        self.selected_window = matched
        self.config.game.window_title_keyword = matched.title
        self.target_window_value_label.setText(matched.title)
        self._set_status_hint(
            f"\u5df2\u9009\u62e9\u76ee\u6807\u7a97\u53e3\uff1a{matched.title}"
        )
        self.logger.info(
            "\u5df2\u9009\u62e9\u76ee\u6807\u7a97\u53e3: %s (hwnd=%s)",
            matched.title,
            matched.hwnd,
        )

    def _on_window_selection_changed(self) -> None:
        current_item = self.window_list_widget.currentItem()
        if current_item is None or not self.window_list_widget.isEnabled():
            return
        self.logger.info(
            "\u5f53\u524d\u9ad8\u4eae\u7a97\u53e3: %s",
            current_item.text().strip(),
        )

    def save_config(self) -> None:
        self.config.chat_region = ChatRegion(
            left=self.left_spinbox.value(),
            top=self.top_spinbox.value(),
            width=self.width_spinbox.value(),
            height=self.height_spinbox.value(),
        )

        if self.selected_window is not None:
            self.config.game.window_title_keyword = self.selected_window.title

        try:
            self.config_loader.save(self.config)
        except RuntimeError as exc:
            QMessageBox.critical(self, "\u4fdd\u5b58\u5931\u8d25", str(exc))
            return

        self.update_chat_region_display(self.config.chat_region)
        self._rebuild_monitor_service()
        self._set_status_hint(
            "\u914d\u7f6e\u5df2\u4fdd\u5b58\uff0c\u4e0b\u6b21\u626b\u63cf\u5c06\u4f7f\u7528\u6700\u65b0\u533a\u57df\u5750\u6807\u3002"
        )
        self.logger.info(
            "\u914d\u7f6e\u5df2\u4fdd\u5b58\uff0c\u804a\u5929\u6846\u533a\u57df\u5df2\u66f4\u65b0"
        )
        QMessageBox.information(
            self,
            "\u4fdd\u5b58\u6210\u529f",
            "\u914d\u7f6e\u5df2\u6210\u529f\u4fdd\u5b58\u5230 YAML \u6587\u4ef6\u3002",
        )

    def test_ocr(self) -> None:
        self._sync_form_to_config()
        self._rebuild_monitor_service()
        self._set_status_hint(
            "\u6b63\u5728\u6267\u884c\u4e00\u6b21 OCR \u6d4b\u8bd5..."
        )

        try:
            update = self.monitor_service.scan_once()
        except Exception as exc:
            self.logger.exception("\u6d4b\u8bd5 OCR \u5931\u8d25")
            QMessageBox.critical(self, "\u6d4b\u8bd5 OCR \u5931\u8d25", str(exc))
            self._set_status_hint(
                f"\u6d4b\u8bd5 OCR \u5931\u8d25\uff1a{exc}"
            )
            return

        self._apply_monitor_update(update)
        self.logger.info("\u6d4b\u8bd5 OCR \u5b8c\u6210")

    def start_monitoring(self) -> None:
        self._sync_form_to_config()

        if self.monitor_thread is not None and self.monitor_thread.isRunning():
            self.logger.info("Monitor thread is already running")
            self._set_status_hint(
                "\u76d1\u63a7\u7ebf\u7a0b\u5df2\u5728\u8fd0\u884c\u4e2d\u3002"
            )
            return

        self._rebuild_monitor_service()
        self.monitor_thread = MonitorThread(self.monitor_service)
        self.monitor_thread.scan_result.connect(self._handle_scan_result)
        self.monitor_thread.scan_error.connect(self._handle_scan_error)
        self.monitor_thread.status_changed.connect(self._handle_thread_status)
        self.monitor_thread.finished.connect(self._on_monitor_thread_finished)
        self.monitor_thread.start()

        if self.selected_window is None:
            self.logger.info(
                "\u672a\u9009\u62e9\u7a97\u53e3\uff0c\u76d1\u63a7\u5c06\u6309\u5f53\u524d\u5750\u6807\u533a\u57df\u626b\u63cf"
            )
            self._set_status_hint(
                "\u672a\u9009\u62e9\u7a97\u53e3\uff0c\u76d1\u63a7\u5c06\u6309\u5f53\u524d\u5750\u6807\u533a\u57df\u626b\u63cf\u3002"
            )
        else:
            self._set_status_hint(
                "\u540e\u53f0\u76d1\u63a7\u5df2\u542f\u52a8\uff0c\u6b63\u5728\u6309\u8bbe\u5b9a\u95f4\u9694\u626b\u63cf\u3002"
            )

        self.set_status(AppStatus.MONITORING)
        self.logger.info(
            "\u76d1\u63a7\u72b6\u6001\u5df2\u5207\u6362\u4e3a\uff1a%s",
            AppStatus.MONITORING.value,
        )

    def pause_monitoring(self) -> None:
        if self.monitor_thread is not None and self.monitor_thread.isRunning():
            self.monitor_thread.stop()

        self.set_status(AppStatus.PAUSED)
        self._set_status_hint(
            "\u76d1\u63a7\u5df2\u6682\u505c\uff0c\u540e\u53f0\u626b\u63cf\u5df2\u505c\u6b62\u3002"
        )
        self.logger.info(
            "\u76d1\u63a7\u72b6\u6001\u5df2\u5207\u6362\u4e3a\uff1a%s",
            AppStatus.PAUSED.value,
        )

    def set_status(self, status: AppStatus) -> None:
        self.current_status = status
        self.status_value_label.setText(status.value)
        if self.selected_window is None:
            self.target_window_value_label.setText("\u672a\u9009\u62e9\u7a97\u53e3")
        else:
            self.target_window_value_label.setText(self.selected_window.title)

    def update_chat_region_display(self, region: ChatRegion) -> None:
        self.chat_region_value_label.setText(
            f"left={region.left}, top={region.top}, width={region.width}, height={region.height}"
        )

    def _sync_form_to_config(self) -> None:
        self.config.chat_region = ChatRegion(
            left=self.left_spinbox.value(),
            top=self.top_spinbox.value(),
            width=self.width_spinbox.value(),
            height=self.height_spinbox.value(),
        )
        if self.selected_window is not None:
            self.config.game.window_title_keyword = self.selected_window.title
        self.update_chat_region_display(self.config.chat_region)

    def _apply_monitor_update(self, update: MonitorUpdate) -> None:
        ocr_text = (
            update.ocr_result.cleaned_text
            or "\u672a\u8bc6\u522b\u5230\u6587\u672c\u5185\u5bb9"
        )
        self.ocr_result_text_edit.setPlainText(ocr_text)

        if update.extraction_result.trigger_message:
            context_text = "\n".join(update.extraction_result.context_lines)
            display_text = update.extraction_result.trigger_message
            if context_text:
                display_text = (
                    f"{update.extraction_result.trigger_message}\n\n"
                    f"\u4e0a\u4e0b\u6587\uff1a\n{context_text}"
                )
            self.trigger_message_text_edit.setPlainText(display_text)
        elif update.is_duplicate:
            self.trigger_message_text_edit.setPlainText(
                "\u91cd\u590d\u89e6\u53d1\u6d88\u606f\u5df2\u5ffd\u7565\u3002"
            )
        else:
            self.trigger_message_text_edit.setPlainText(
                "\u672c\u6b21\u626b\u63cf\u672a\u68c0\u6d4b\u5230\u65b0\u7684 @\u6211 \u6d88\u606f\u3002"
            )

        self.last_scan_time_value_label.setText(update.last_scan_time)
        self._set_status_hint(update.status_message)

    def _handle_scan_result(self, update: object) -> None:
        if not isinstance(update, MonitorUpdate):
            self.logger.warning("Received unknown scan result type")
            return

        self._apply_monitor_update(update)

    def _handle_scan_error(self, message: str) -> None:
        self._set_status_hint(f"\u626b\u63cf\u5931\u8d25\uff1a{message}")
        self.logger.error("\u540e\u53f0\u626b\u63cf\u5931\u8d25\uff1a%s", message)

    def _handle_thread_status(self, message: str) -> None:
        self._set_status_hint(message)
        self.logger.info("\u76d1\u63a7\u7ebf\u7a0b\u72b6\u6001\uff1a%s", message)

    def _on_monitor_thread_finished(self) -> None:
        self.logger.info("\u76d1\u63a7\u7ebf\u7a0b\u5df2\u7ed3\u675f")
        if self.current_status == AppStatus.MONITORING:
            self.set_status(AppStatus.PAUSED)

    def _set_status_hint(self, text: str) -> None:
        self.last_status_hint_label.setText(text)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.monitor_thread is not None and self.monitor_thread.isRunning():
            self.monitor_thread.stop()
        super().closeEvent(event)
