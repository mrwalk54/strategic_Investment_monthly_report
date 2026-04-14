from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.services.business_profile_infer import INFER_MODE_LABELS, INFER_MODE_MIXED, ALL_INFER_MODES


class SettingsPage(QWidget):
    save_requested = Signal()
    add_company_requested = Signal(str)
    remove_company_requested = Signal()
    infer_business_requested = Signal(str)
    business_profile_company_changed = Signal(str)
    business_profile_text_changed = Signal(str)
    add_attachment_requested = Signal(str)
    remove_attachment_requested = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        title = QLabel("系统设置")
        title.setStyleSheet("font-size:22px;font-weight:700;")
        layout.addWidget(title)

        api_box = QGroupBox("模型与接口")
        form = QFormLayout(api_box)
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.base_url_edit = QLineEdit()
        self.model_edit = QLineEdit()
        form.addRow("API Key", self.api_key_edit)
        form.addRow("Base URL", self.base_url_edit)
        form.addRow("Model", self.model_edit)
        layout.addWidget(api_box)

        company_box = QGroupBox("公司名称库")
        company_layout = QVBoxLayout(company_box)
        self.company_list = QListWidget()
        company_layout.addWidget(self.company_list)

        company_row = QHBoxLayout()
        self.company_input = QLineEdit()
        self.company_input.setPlaceholderText("输入新公司名称")
        self.add_btn = QPushButton("新增")
        self.remove_btn = QPushButton("删除选中")
        self.remove_btn.setStyleSheet("background:#a11d2f;")
        company_row.addWidget(self.company_input)
        company_row.addWidget(self.add_btn)
        company_row.addWidget(self.remove_btn)
        company_layout.addLayout(company_row)
        layout.addWidget(company_box)

        profile_box = QGroupBox("公司近期业务推测")
        profile_layout = QVBoxLayout(profile_box)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("推测方式"))
        self.infer_mode_combo = QComboBox()
        self.infer_mode_combo.setMinimumWidth(200)
        for mode in ALL_INFER_MODES:
            self.infer_mode_combo.addItem(INFER_MODE_LABELS[mode], mode)
        idx = self.infer_mode_combo.findData(INFER_MODE_MIXED)
        if idx >= 0:
            self.infer_mode_combo.setCurrentIndex(idx)
        mode_row.addWidget(self.infer_mode_combo, 1)
        profile_layout.addLayout(mode_row)

        attach_box = QGroupBox("用户上传附件（PDF / DOCX / TXT）")
        attach_layout = QVBoxLayout(attach_box)
        hint = QLabel(".doc 请先另存为 .docx；扫描件/纯图 PDF 将自动 OCR；附件按当前所选公司分别保存。")
        hint.setStyleSheet("color:#52627c;font-size:12px;")
        attach_layout.addWidget(hint)
        self.attachment_list = QListWidget()
        self.attachment_list.setMinimumHeight(90)
        attach_layout.addWidget(self.attachment_list)
        attach_btn_row = QHBoxLayout()
        self.add_attachment_btn = QPushButton("添加附件")
        self.remove_attachment_btn = QPushButton("移除选中")
        self.remove_attachment_btn.setStyleSheet("background:#a11d2f;")
        attach_btn_row.addWidget(self.add_attachment_btn)
        attach_btn_row.addWidget(self.remove_attachment_btn)
        attach_layout.addLayout(attach_btn_row)
        profile_layout.addWidget(attach_box)

        infer_row = QHBoxLayout()
        self.infer_company_combo = QComboBox()
        self.infer_company_combo.setMinimumWidth(220)
        self.infer_business_btn = QPushButton("推测近期业务")
        self.infer_business_btn.setStyleSheet("background:#1d4ed8;")
        infer_row.addWidget(QLabel("公司"))
        infer_row.addWidget(self.infer_company_combo, 1)
        infer_row.addWidget(self.infer_business_btn)
        profile_layout.addLayout(infer_row)
        self.business_profile_edit = QTextEdit()
        self.business_profile_edit.setPlaceholderText("点击“推测近期业务”后，这里会显示该公司的近期业务总结推测。")
        self.business_profile_edit.setMinimumHeight(140)
        profile_layout.addWidget(self.business_profile_edit)
        layout.addWidget(profile_box)

        self.save_btn = QPushButton("保存设置")
        self.save_btn.setStyleSheet("background:#0f766e;")
        layout.addWidget(self.save_btn)
        layout.addStretch(1)

        self.save_btn.clicked.connect(self.save_requested.emit)
        self.add_btn.clicked.connect(self._on_add_clicked)
        self.remove_btn.clicked.connect(self.remove_company_requested.emit)
        self.infer_business_btn.clicked.connect(self._on_infer_business_clicked)
        self.infer_company_combo.currentTextChanged.connect(self.business_profile_company_changed.emit)
        self.business_profile_edit.textChanged.connect(self._on_business_profile_text_changed)
        self.company_list.currentTextChanged.connect(self._on_company_list_changed)
        self.add_attachment_btn.clicked.connect(self._on_add_attachment_clicked)
        self.remove_attachment_btn.clicked.connect(self._on_remove_attachment_clicked)

    def _on_add_clicked(self) -> None:
        self.add_company_requested.emit(self.company_input.text().strip())

    def _on_infer_business_clicked(self) -> None:
        company_name = self.infer_company_combo.currentText().strip()
        if company_name:
            self.infer_business_requested.emit(company_name)

    def _on_add_attachment_clicked(self) -> None:
        company_name = self.selected_business_company()
        if company_name:
            self.add_attachment_requested.emit(company_name)

    def _on_remove_attachment_clicked(self) -> None:
        company_name = self.selected_business_company()
        item = self.attachment_list.currentItem()
        if not company_name or item is None:
            return
        path_str = item.data(256)
        if path_str:
            self.remove_attachment_requested.emit(company_name, str(path_str))

    def _on_business_profile_text_changed(self) -> None:
        self.business_profile_text_changed.emit(self.business_profile_edit.toPlainText())

    def _on_company_list_changed(self, company_name: str) -> None:
        company_name = company_name.strip()
        if not company_name:
            return
        if self.infer_company_combo.currentText() != company_name:
            self.infer_company_combo.setCurrentText(company_name)
        else:
            self.business_profile_company_changed.emit(company_name)

    def set_business_profile_companies(self, companies: list[str]) -> None:
        current = self.infer_company_combo.currentText()
        self.infer_company_combo.blockSignals(True)
        self.infer_company_combo.clear()
        self.infer_company_combo.addItems(companies)
        if current and current in companies:
            self.infer_company_combo.setCurrentText(current)
        self.infer_company_combo.blockSignals(False)
        if self.infer_company_combo.currentText():
            self.business_profile_company_changed.emit(self.infer_company_combo.currentText())

    def set_business_profile_text(self, text: str) -> None:
        self.business_profile_edit.blockSignals(True)
        self.business_profile_edit.setPlainText(text)
        self.business_profile_edit.blockSignals(False)

    def selected_business_company(self) -> str:
        return self.infer_company_combo.currentText().strip()

    def get_infer_mode(self) -> str:
        data = self.infer_mode_combo.currentData()
        return str(data) if data else INFER_MODE_MIXED

    def set_infer_mode(self, mode: str) -> None:
        idx = self.infer_mode_combo.findData(mode)
        if idx >= 0:
            self.infer_mode_combo.setCurrentIndex(idx)

    def set_attachment_paths(self, paths: list[str]) -> None:
        self.attachment_list.clear()
        for raw in paths:
            if not str(raw).strip():
                continue
            p = Path(raw)
            label = p.name if p.name else raw
            item = QListWidgetItem(label)
            item.setData(256, str(raw))
            item.setToolTip(str(raw))
            self.attachment_list.addItem(item)
