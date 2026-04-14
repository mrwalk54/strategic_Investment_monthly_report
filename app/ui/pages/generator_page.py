from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class GeneratorPage(QWidget):
    generate_requested = Signal(str, str)
    export_pdf_requested = Signal()
    open_html_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        title = QLabel("月报生成")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(title)

        form_box = QGroupBox("生成参数")
        form_layout = QFormLayout(form_box)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.company_combo = QComboBox()
        form_layout.addRow("公司名称", self.company_combo)

        self.requirement_edit = QTextEdit()
        self.requirement_edit.setMinimumHeight(120)
        self.requirement_edit.setPlaceholderText("例如：重点关注低空经济、应急装备和省属企业产业协同。")
        form_layout.addRow("补充需求", self.requirement_edit)
        layout.addWidget(form_box)

        btn_row = QHBoxLayout()
        self.generate_btn = QPushButton("一键生成本月月报")
        self.open_html_btn = QPushButton("打开HTML")
        self.export_pdf_btn = QPushButton("转PDF")
        self.open_html_btn.setStyleSheet("background:#4a5d7a;")
        self.export_pdf_btn.setStyleSheet("background:#0f766e;")
        btn_row.addWidget(self.generate_btn)
        btn_row.addWidget(self.open_html_btn)
        btn_row.addWidget(self.export_pdf_btn)
        layout.addLayout(btn_row)

        self.status_label = QLabel("状态：等待生成")
        self.status_label.setStyleSheet("color:#52627c;font-weight:600;")
        layout.addWidget(self.status_label)

        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setPlaceholderText("生成日志与步骤信息")
        layout.addWidget(self.log_edit)
        layout.addStretch(1)

        self._generating = False
        self._pdf_export_busy = False

        self.generate_btn.clicked.connect(self._on_generate_clicked)
        self.open_html_btn.clicked.connect(self.open_html_requested.emit)
        self.export_pdf_btn.clicked.connect(self.export_pdf_requested.emit)

    def set_companies(self, companies: list[str]) -> None:
        self.company_combo.clear()
        self.company_combo.addItems(companies)

    def append_log(self, message: str) -> None:
        self.log_edit.append(message)
        self.status_label.setText(f"状态：{message}")

    def set_generating(self, is_generating: bool) -> None:
        self._generating = is_generating
        self._update_action_buttons()
        if is_generating:
            self.status_label.setText("状态：正在生成，请稍候...")
        elif "正在生成" in self.status_label.text():
            self.status_label.setText("状态：等待生成")

    def set_pdf_export_busy(self, busy: bool) -> None:
        """后台导出 PDF 时禁用本页「一键生成」与「转PDF」。"""
        self._pdf_export_busy = busy
        self._update_action_buttons()

    def _update_action_buttons(self) -> None:
        self.generate_btn.setEnabled(not self._generating and not self._pdf_export_busy)
        self.export_pdf_btn.setEnabled(not self._generating and not self._pdf_export_busy)

    def _on_generate_clicked(self) -> None:
        self.generate_requested.emit(
            self.company_combo.currentText().strip(),
            self.requirement_edit.toPlainText().strip(),
        )
