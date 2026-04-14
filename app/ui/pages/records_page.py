from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class RecordsPage(QWidget):
    refresh_requested = Signal()
    open_selected_html_requested = Signal()
    export_selected_pdf_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        title = QLabel("生成记录")
        title.setStyleSheet("font-size:22px;font-weight:700;")
        layout.addWidget(title)

        header = QHBoxLayout()
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setStyleSheet("background:#4a5d7a;")
        header.addWidget(self.refresh_btn)
        header.addStretch(1)
        layout.addLayout(header)

        list_box = QGroupBox("历史任务")
        list_layout = QVBoxLayout(list_box)
        self.records_list = QListWidget()
        list_layout.addWidget(self.records_list)
        layout.addWidget(list_box)

        btn_row = QHBoxLayout()
        self.open_html_btn = QPushButton("查看HTML")
        self.export_pdf_btn = QPushButton("导出PDF")
        self.open_html_btn.setStyleSheet("background:#4a5d7a;")
        self.export_pdf_btn.setStyleSheet("background:#0f766e;")
        btn_row.addWidget(self.open_html_btn)
        btn_row.addWidget(self.export_pdf_btn)
        layout.addLayout(btn_row)

        detail_box = QGroupBox("记录详情")
        detail_layout = QVBoxLayout(detail_box)
        self.detail = QTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("选择一条记录后可查看详情信息。")
        detail_layout.addWidget(self.detail)
        layout.addWidget(detail_box)
        layout.addStretch(1)

        self.refresh_btn.clicked.connect(self.refresh_requested.emit)
        self.open_html_btn.clicked.connect(self.open_selected_html_requested.emit)
        self.export_pdf_btn.clicked.connect(self.export_selected_pdf_requested.emit)

    def set_pdf_export_busy(self, busy: bool) -> None:
        """后台导出 PDF 时禁用本页「导出PDF」。"""
        self.export_pdf_btn.setEnabled(not busy)
